from __future__ import annotations

import os
import sys
import sysconfig
from contextlib import contextmanager, nullcontext, suppress
from functools import cached_property
from os.path import isabs
from typing import TYPE_CHECKING

from hatch.config.constants import AppEnvVars
from hatch.env.plugin.interface import EnvironmentInterface
from hatch.env.utils import add_verbosity_flag
from hatch.utils.fs import Path
from hatch.utils.shells import ShellManager
from hatch.utils.structures import EnvVars
from hatch.venv.core import UVVirtualEnv, VirtualEnv

FREETHREADED_BUILD = bool(sysconfig.get_config_var("Py_GIL_DISABLED"))

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Sequence

    from packaging.specifiers import SpecifierSet
    from python_discovery import PythonInfo

    from hatch.dep.core import Dependency
    from hatch.dep.sync import InstalledDistributions
    from hatch.python.core import PythonManager


class VirtualEnvironment(EnvironmentInterface):
    PLUGIN_NAME = "virtual"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        project_id = self.root.id
        project_is_script = self.root.is_file()
        project_name = (
            project_id
            if project_is_script
            else self.metadata.name
            if "project" in self.metadata.config
            else f"{project_id}-unmanaged"
        )
        venv_name = project_name if self.name == "default" else self.name

        # Conditions requiring a flat structure for build env
        if (
            self.isolated_data_directory == self.platform.home / ".virtualenvs"
            or self.root in self.isolated_data_directory.resolve().parents
        ):
            app_virtual_env_path = self.isolated_data_directory / venv_name
        else:
            app_virtual_env_path = self.isolated_data_directory / project_name / project_id / venv_name

        # Explicit path
        chosen_directory = self.get_env_var_option("path") or self.config.get("path", "")
        if chosen_directory:
            self.storage_path = self.data_directory / project_name / project_id
            self.virtual_env_path = (
                Path(chosen_directory) if isabs(chosen_directory) else (self.root / chosen_directory).resolve()
            )
        elif project_is_script:
            self.storage_path = self.virtual_env_path = self.isolated_data_directory / venv_name
        # Conditions requiring a flat structure
        elif (
            self.data_directory == self.platform.home / ".virtualenvs"
            or self.root in self.data_directory.resolve().parents
        ):
            self.storage_path = self.data_directory
            self.virtual_env_path = self.storage_path / venv_name
        # Otherwise the defined app path
        else:
            self.storage_path = self.data_directory / project_name / project_id
            self.virtual_env_path = self.storage_path / venv_name

        self.virtual_env = self.virtual_env_cls(self.virtual_env_path, self.platform, self.verbosity)
        self.build_virtual_env = self.virtual_env_cls(
            app_virtual_env_path.parent / f"{app_virtual_env_path.name}-build", self.platform, self.verbosity
        )
        self.shells = ShellManager(self)

        self._parent_python = None

    @cached_property
    def use_uv(self) -> bool:
        return self.installer == "uv" or bool(self.explicit_uv_path)

    @cached_property
    def installer(self) -> str:
        return self.config.get("installer", "pip")

    @cached_property
    def explicit_uv_path(self) -> str:
        return self.get_env_var_option("uv_path") or self.config.get("uv-path", "")

    @cached_property
    def virtual_env_cls(self) -> type[VirtualEnv]:
        return UVVirtualEnv if self.use_uv else VirtualEnv

    def expose_uv(self):
        if not (self.use_uv or self.uv_path):
            return nullcontext()

        return EnvVars({"HATCH_UV": self.uv_path})

    @cached_property
    def uv_path(self) -> str:
        if self.explicit_uv_path:
            return self.explicit_uv_path

        from hatch.env.internal import is_default_environment

        env_name = "hatch-uv"
        if not (
            # Prevent recursive loop
            self.name == env_name
            # Only if dependencies have been set by the user
            or is_default_environment(env_name, self.app.project.config.internal_envs[env_name])
        ):
            uv_env = self.app.project.get_environment(env_name)
            self.app.project.prepare_environment(uv_env, keep_env=bool(os.environ.get(AppEnvVars.KEEP_ENV)))
            with uv_env:
                return self.platform.modules.shutil.which("uv")

        import sysconfig

        scripts_dir = sysconfig.get_path("scripts")
        old_path = os.environ.get("PATH", os.defpath)
        new_path = f"{scripts_dir}{os.pathsep}{old_path}"
        return self.platform.modules.shutil.which("uv", path=new_path)

    @cached_property
    def distributions(self) -> InstalledDistributions:
        from hatch.dep.sync import InstalledDistributions

        return InstalledDistributions(sys_path=self.virtual_env.sys_path, environment=self.virtual_env.environment)

    @cached_property
    def missing_dependencies(self) -> list[Dependency]:
        return self.distributions.missing_dependencies(self.all_dependencies_complex)

    def add_additional_dependencies(self, dependencies: Sequence[Dependency]) -> None:
        super().add_additional_dependencies(dependencies)
        # The distributions snapshot predates any packages installed since it was taken
        for attr in ("distributions", "missing_dependencies"):
            vars(self).pop(attr, None)

    @staticmethod
    def get_option_types() -> dict:
        return {
            "system-packages": bool,
            "path": str,
            "python-sources": list,
            "installer": str,
            "uv-path": str,
            "locker": str,
        }

    def activate(self):
        self.virtual_env.activate()

    def deactivate(self):
        self.virtual_env.deactivate()

    def find(self):
        return self.virtual_env_path

    def create(self):
        if self.root in self.storage_path.parents:
            # Although it would be nice to support Mercurial, only Git supports multiple ignore files. See:
            # https://github.com/pytest-dev/pytest/issues/3286#issuecomment-421439197
            vcs_ignore_file = self.storage_path / ".gitignore"
            if not vcs_ignore_file.is_file():
                vcs_ignore_file.ensure_parent_dir_exists()
                vcs_ignore_file.write_text(
                    """\
# This file was automatically created by Hatch
*
"""
                )

        with self.expose_uv():
            self.virtual_env.create(self.parent_python, allow_system_packages=self.config.get("system-packages", False))

    def remove(self):
        self.virtual_env.remove()
        self.build_virtual_env.remove()

        # Clean up root directory of all virtual environments belonging to the project
        if self.storage_path != self.platform.home / ".virtualenvs" and self.storage_path.is_dir():
            entries = [entry.name for entry in self.storage_path.iterdir()]
            if not entries or (entries == [".gitignore"] and self.root in self.storage_path.parents):
                self.storage_path.remove()

    def exists(self):
        return self.virtual_env.exists()

    def install_project(self):
        with self.safe_activation():
            self.platform.check_command(
                self.construct_pip_install_command([
                    self.apply_features(str(self.root)),
                    *self.source_redirected_install_args(),
                ])
            )

    def install_project_dev_mode(self):
        with self.safe_activation():
            self.platform.check_command(
                self.construct_pip_install_command([
                    "--editable",
                    self.apply_features(str(self.root)),
                    *self.source_redirected_install_args(),
                ])
            )

    def source_redirected_install_args(self) -> list[str]:
        """
        The project's own dependencies that a
        [sources](../../config/environment/sources.md) entry redirects away from the
        index, as installer arguments.

        `sync_dependencies` installs these, but it runs after the project install, and
        the project install resolves the project's requirements itself: `pip install .`
        looks a redirected dependency up on the index, so a local or unpublished package
        fails with `No matching distribution found` and a published one is installed
        twice. Carrying them on the project install command resolves both in one pass.
        """
        from hatch.dep.core import Dependency
        from hatch.project.sources import decorate_dependencies

        project_dependencies = [Dependency(dependency) for dependency in self.metadata.core.dependencies]
        optional_dependencies = self.metadata.core.optional_dependencies
        for feature in self.features:
            project_dependencies.extend(Dependency(dependency) for dependency in optional_dependencies.get(feature, []))

        install_args: list[str] = []
        for dependency in decorate_dependencies(
            project_dependencies, self.sources, str(self.root), self.source_workspace_members
        ):
            if dependency.url is None:
                continue

            if dependency.editable and dependency.path is not None:
                install_args.extend(["--editable", str(dependency.path)])
            else:
                install_args.append(str(dependency))

        return install_args

    def uv_pip_sync_command(self, lockfile_path: Path, *, dry_run: bool = False) -> list[str]:
        command = [self.uv_path, "pip", "sync", str(lockfile_path)]
        for extra in self.features:
            command.extend(["--extra", extra])
        for group in self.dependency_groups:
            command.extend(["--group", group])
        add_verbosity_flag(command, self.verbosity, adjustment=-1)
        if dry_run:
            command.append("--dry-run")
        python_version = self.config.get("python", "")
        if python_version:
            command.extend(["--python", python_version])
        return command

    def dependencies_in_sync(self):
        with self.safe_activation():
            workspace_deps = [dep for dep in self.local_dependencies_complex if dep.path]
            if self.distributions.missing_dependencies(workspace_deps):
                return False

            if self.locked:
                from hatch.env.lock import (
                    LockerNotFoundError,
                    LockerUnsupportedError,
                    get_locker_plugin_class,
                    resolve_lockfile_path,
                )

                lockfile_path = resolve_lockfile_path(self)
                if lockfile_path.is_file():
                    try:
                        locker_cls = get_locker_plugin_class(self.app.project, self)
                    except (LockerNotFoundError, LockerUnsupportedError):
                        return False
                    if not locker_cls.install_matches_lock(self, lockfile_path):
                        return False

            return not self.missing_dependencies

    def sync_dependencies(self):
        with self.safe_activation():
            workspace_deps = [dep for dep in self.local_dependencies_complex if dep.path]
            workspace_names = {dep.name.lower() for dep in self.local_dependencies_complex if dep.path}

            if self.locked:
                from hatch.env.lock import apply_lock_with_locker, resolve_lockfile_path

                lockfile_path = resolve_lockfile_path(self)
                if lockfile_path.is_file():
                    workspace_install_args = []
                    for dep in workspace_deps:
                        if dep.editable:
                            workspace_install_args.extend(["--editable", dep.path])
                        else:
                            workspace_install_args.append(dep.path)

                    if workspace_install_args:
                        all_install_args = list(self.get_source_install_args(self.all_dependencies_complex))
                        all_install_args.extend(workspace_install_args)
                        self.platform.check_command(self.construct_pip_install_command(all_install_args))
                    apply_lock_with_locker(self, lockfile_path)
                    return

            # If we do not have missing dependencies we should not sync
            if not self.missing_dependencies:
                return

            workspace_install_args = []

            for dep in workspace_deps:
                if dep.editable:
                    workspace_install_args.extend(["--editable", dep.path])
                else:
                    workspace_install_args.append(dep.path)

            standard_dependencies = []

            user_editable_dependencies = []

            for dependency in self.missing_dependencies:
                # Skip if already handled as workspace dependency
                if dependency.name.lower() in workspace_names:
                    continue

                if dependency.editable and dependency.path is not None:
                    user_editable_dependencies.append(str(dependency.path))
                else:
                    standard_dependencies.append(str(dependency))

            if not (workspace_install_args or standard_dependencies or user_editable_dependencies):
                return

            all_install_args = list(self.get_source_install_args(self.all_dependencies_complex))
            all_install_args.extend(workspace_install_args)
            all_install_args.extend(standard_dependencies)

            for dep_path in user_editable_dependencies:
                all_install_args.extend(["--editable", dep_path])

            self.platform.check_command(self.construct_pip_install_command(all_install_args))

    @contextmanager
    def command_context(self):
        with self.safe_activation():
            yield

    def construct_pip_install_command(self, args: list[str]):
        if not self.use_uv:
            return super().construct_pip_install_command(args)

        command = [self.uv_path, "pip", "install"]

        # Default to -1 verbosity
        add_verbosity_flag(command, self.verbosity, adjustment=-1)

        command.extend(args)
        return command

    def enter_shell(self, name: str, path: str, args: Iterable[str]):
        shell_executor = getattr(self.shells, f"enter_{name}", None)
        if shell_executor is None:
            # Manually activate in lieu of an activation script
            with self.safe_activation():
                self.platform.exit_with_command([path, *args])
        else:
            with self.expose_uv(), self.get_env_vars():
                shell_executor(path, args, self.virtual_env.executables_directory)

    def check_compatibility(self):
        super().check_compatibility()

        python_version = self.config.get("python", "")
        if (
            os.environ.get(AppEnvVars.PYTHON)
            or self._find_existing_interpreter(python_version) is not None
            or self._get_available_distribution(python_version) is not None
        ):
            return

        message = (
            f"cannot locate Python: {python_version}"
            if python_version
            else "no compatible Python distribution available"
        )
        raise OSError(message)

    @cached_property
    def _preferred_python_version(self):
        version = f"{sys.version_info.major}.{sys.version_info.minor}"

        if FREETHREADED_BUILD:
            version += "t"

        return version

    @cached_property
    def parent_python(self):
        if python_choice := self.config.get("python", ""):
            return self._get_concrete_interpreter_path(python_choice)

        if explicit_default := os.environ.get(AppEnvVars.PYTHON):
            return sys.executable if explicit_default == "self" else explicit_default

        return self._get_concrete_interpreter_path()

    @cached_property
    def python_manager(self) -> PythonManager:
        from hatch.python.core import PythonManager

        return PythonManager(self.isolated_data_directory / ".pythons")

    def get_interpreter_resolver_env(self) -> dict[str, str]:
        env = dict(os.environ)
        python_dirs = [str(dist.python_path.parent) for dist in self.python_manager.get_installed().values()]
        if not python_dirs:
            return env

        internal_path = os.pathsep.join(python_dirs)
        old_path = env.pop("PATH", None)
        env["PATH"] = internal_path if old_path is None else f"{old_path}{os.pathsep}{internal_path}"

        return env

    def upgrade_possible_internal_python(self, python_path: str) -> None:
        if "internal" not in self._python_sources:
            return

        for dist in self.python_manager.get_installed().values():
            if dist.python_path == Path(python_path):
                if dist.needs_update():
                    with self.app.status(f"Updating Python distribution: {dist.name}"):
                        self.python_manager.install(dist.name)

                break

    def _interpreter_is_compatible(self, interpreter: PythonInfo) -> bool:
        return (
            interpreter.executable is not None
            and self._is_stable_path(interpreter.executable)
            and (self.skip_install or self._python_constraint.contains(interpreter.version_str))
        )

    def _get_concrete_interpreter_path(self, python_version: str = "") -> str | None:
        known_resolvers = self._python_resolvers()
        resolvers = [known_resolvers[source] for source in self._python_sources]
        if python_version:
            for resolver in resolvers:
                if (concrete_path := resolver(python_version)) is not None:
                    return concrete_path
        else:
            # Prefer the Python version Hatch is currently using
            for resolver in resolvers:
                if (concrete_path := resolver(self._preferred_python_version)) is not None:
                    return concrete_path

            # Fallback to whatever is compatible
            for resolver in resolvers:
                if (concrete_path := resolver("")) is not None:
                    return concrete_path

        return None

    def _resolve_external_interpreter_path(self, python_version: str) -> str | None:
        if (existing_path := self._find_existing_interpreter(python_version)) is not None:
            self.upgrade_possible_internal_python(existing_path)
            return existing_path

        return None

    def _resolve_internal_interpreter_path(self, python_version: str) -> str | None:
        if (available_distribution := self._get_available_distribution(python_version)) is not None:
            with self.app.status(f"Installing Python distribution: {available_distribution}"):
                dist = self.python_manager.install(available_distribution)

            return str(dist.python_path)

        return None

    def _find_existing_interpreter(self, python_version: str = "") -> str | None:
        import python_discovery

        python_info = python_discovery.get_interpreter(
            python_version, (), env=self.get_interpreter_resolver_env(), predicate=self._interpreter_is_compatible
        )
        return None if python_info is None else python_info.executable

    def _get_available_distribution(self, python_version: str = "") -> str | None:
        from hatch.python.resolve import get_compatible_distributions, normalize_distribution_name

        # Free-threaded selectors like `3.14t` are never compatible distributions in their own
        # right, so candidates are matched on the base version but installed under the selector
        compatible_distributions = get_compatible_distributions()
        installed_distributions = set(self.python_manager.get_installed())

        if not python_version:
            # Only try providing CPython distributions, and never automatically select a
            # prerelease since that is only ever an explicit choice
            available_distributions = [
                name
                for name, distribution in compatible_distributions.items()
                if not name.startswith("pypy") and not distribution.version.is_prerelease
            ]

            # Prioritize the version that Hatch is currently using, if available, keeping the
            # free-threaded selector ahead of its base version so that free-threaded builds do
            # not silently receive a GIL-enabled interpreter
            preferred_distribution = self._preferred_python_version
            base_distribution = normalize_distribution_name(preferred_distribution)
            with suppress(ValueError):
                available_distributions.remove(base_distribution)
                available_distributions.append(base_distribution)
                if preferred_distribution != base_distribution:
                    available_distributions.append(preferred_distribution)

            # Latest first
            available_distributions.reverse()
        elif normalize_distribution_name(python_version) in compatible_distributions:
            available_distributions = [python_version]
        else:
            return None

        for available_distribution in available_distributions:
            if available_distribution in installed_distributions:
                continue

            minor_version = (
                available_distribution.replace("pypy", "", 1)
                if available_distribution.startswith("pypy")
                else normalize_distribution_name(available_distribution)
            )
            if not self._python_constraint.contains(minor_version):
                continue

            return available_distribution

        return None

    def _is_stable_path(self, executable: str) -> bool:
        path = Path(executable).resolve()
        parents = path.parents

        # https://pypa.github.io/pipx/how-pipx-works/
        if (Path.home() / ".local" / "pipx" / "venvs") in parents:
            return False

        from platformdirs import user_data_dir

        # https://github.com/ofek/pyapp/blob/v0.13.0/src/app.rs#L27
        if Path(user_data_dir("pyapp", appauthor=False)) in parents:
            return False

        # via Windows store
        if self.platform.windows and str(path).endswith("WindowsApps\\python.exe"):
            return False

        # via Homebrew
        return not (self.platform.macos and Path("/usr/local/Cellar") in parents)

    @cached_property
    def _python_sources(self) -> list[str]:
        return self.config.get("python-sources") or ["external", "internal"]

    def _python_resolvers(self) -> dict[str, Callable[[str], str | None]]:
        return {
            "external": self._resolve_external_interpreter_path,
            "internal": self._resolve_internal_interpreter_path,
        }

    @cached_property
    def _python_constraint(self) -> SpecifierSet:
        from packaging.specifiers import SpecifierSet

        # Note that we do not support this field being dynamic because if we were to set up the
        # build environment to retrieve the field then we would be stuck because we need to use
        # a satisfactory version to set up the environment
        return SpecifierSet(self.metadata.config.get("project", {}).get("requires-python", ""))

    @contextmanager
    def safe_activation(self):
        # In order of precedence:
        # - This environment
        # - UV
        # - User-defined environment variables
        with self.get_env_vars(), self.expose_uv(), self:
            yield
