import os
import shutil
import sys

import pytest

from hatch.config.constants import AppEnvVars, ConfigEnvVars
from hatch.env.utils import get_env_var
from hatch.project.core import Project
from hatch.utils.structures import EnvVars
from hatch.venv.core import UVVirtualEnv, VirtualEnv
from hatchling.utils.constants import DEFAULT_BUILD_SCRIPT, DEFAULT_CONFIG_FILE
from hatchling.utils.fs import path_to_uri


def test_undefined(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 1
    assert result.output == helpers.dedent(
        """
        Environment `test` is not defined by project config
        """
    )


def test_unknown_type(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.config.envs["default"])
    config["type"] = "foo"
    helpers.update_project_environment(project, "default", config)
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 1
    assert result.output == helpers.dedent(
        """
        Environment `test` has unknown type: foo
        """
    )


def test_new(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {},
    }

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"


def test_uv_shipped(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {"skip-install": True, "installer": "uv", **project.config.envs["default"]},
    )
    helpers.update_project_environment(project, "test", {})

    with (
        project_path.as_cwd(),
        EnvVars({ConfigEnvVars.DATA: str(data_path)}, exclude=[get_env_var(plugin_name="virtual", option="uv_path")]),
    ):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"


@pytest.mark.requires_internet
def test_uv_env(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {"skip-install": True, "installer": "uv", **project.config.envs["default"]},
    )
    helpers.update_project_environment(project, "hatch-uv", {"dependencies": ["uv>=0.1.31"]})
    helpers.update_project_environment(project, "test", {})

    with (
        project_path.as_cwd(),
        EnvVars({ConfigEnvVars.DATA: str(data_path)}, exclude=[get_env_var(plugin_name="virtual", option="uv_path")]),
    ):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Creating environment: hatch-uv
        Checking dependencies
        Syncing dependencies
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 2

    assert sorted(p.name for p in env_dirs) == ["hatch-uv", "test"]


def test_new_selected_python(hatch, helpers, temp_dir, config_file, python_on_path, mocker):
    mocker.patch("sys.executable")

    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path), AppEnvVars.PYTHON: python_on_path}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {},
    }

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"


def test_selected_absolute_directory(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.model.dirs.env = {"virtual": "$VENVS_DIR"}
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    env_data_path = temp_dir / ".venvs"

    project = Project(project_path)
    assert project.config.envs == {"default": {"type": "virtual"}}
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd({"VENVS_DIR": str(env_data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {},
    }

    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"


def test_option_absolute_directory(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.model.dirs.env = {"virtual": "$VENVS_DIR"}
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    env_data_path = temp_dir / ".venvs"
    env_path = temp_dir / "foo"

    project = Project(project_path)
    assert project.config.envs == {"default": {"type": "virtual"}}
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {"path": str(env_path)})

    with project_path.as_cwd({"VENVS_DIR": str(env_data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True, "path": str(env_path)},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"path": str(env_path)},
    }

    assert not env_data_path.is_dir()
    assert env_path.is_dir()


def test_env_var_absolute_directory(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.model.dirs.env = {"virtual": "$VENVS_DIR"}
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    env_data_path = temp_dir / ".venvs"
    env_path = temp_dir / "foo"
    env_path_overridden = temp_dir / "bar"

    project = Project(project_path)
    assert project.config.envs == {"default": {"type": "virtual"}}
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {"path": str(env_path_overridden)})

    with project_path.as_cwd({"VENVS_DIR": str(env_data_path), "HATCH_ENV_TYPE_VIRTUAL_PATH": str(env_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True, "path": str(env_path_overridden)},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"path": str(env_path_overridden)},
    }

    assert not env_data_path.is_dir()
    assert env_path.is_dir()


def test_selected_local_directory(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.model.dirs.env = {"virtual": "$VENVS_DIR"}
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {"matrix": [{"version": ["9000", "42"]}]})

    with project_path.as_cwd({"VENVS_DIR": ".hatch"}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Checking dependencies
        """
    )

    with project_path.as_cwd({"VENVS_DIR": ".hatch"}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test.9000
        Checking dependencies
        Creating environment: test.42
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test.9000": {"type": "virtual", "skip-install": True},
        "test.42": {"type": "virtual", "skip-install": True},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"matrix": [{"version": ["9000", "42"]}]},
    }

    env_data_path = project_path / ".hatch"
    assert env_data_path.is_dir()

    env_dirs = list(env_data_path.iterdir())
    assert len(env_dirs) == 4

    assert sorted(entry.name for entry in env_dirs) == [".gitignore", "my-app", "test.42", "test.9000"]


def test_option_local_directory(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.model.dirs.env = {"virtual": "$VENVS_DIR"}
    config_file.save()

    project_name = "My.App"
    env_data_path = temp_dir / ".venvs"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"

    project = Project(project_path)
    assert project.config.envs == {"default": {"type": "virtual"}}
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {"path": ".venv"})

    with project_path.as_cwd({"VENVS_DIR": str(env_data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True, "path": ".venv"},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"path": ".venv"},
    }
    assert not env_data_path.is_dir()
    assert (project_path / ".venv").is_dir()


def test_env_var_local_directory(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.model.dirs.env = {"virtual": "$VENVS_DIR"}
    config_file.save()

    project_name = "My.App"
    env_data_path = temp_dir / ".venvs"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"

    project = Project(project_path)
    assert project.config.envs == {"default": {"type": "virtual"}}
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {"path": ".foo"})

    with project_path.as_cwd({"VENVS_DIR": str(env_data_path), "HATCH_ENV_TYPE_VIRTUAL_PATH": ".venv"}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"type": "virtual", "skip-install": True, "path": ".foo"},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"path": ".foo"},
    }
    assert not env_data_path.is_dir()
    assert (project_path / ".venv").is_dir()


def test_enter_project_directory(hatch, config_file, helpers, temp_dir):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = "foo"
    config_file.model.mode = "project"
    config_file.model.project = project
    config_file.model.projects = {project: str(project_path)}
    config_file.save()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {})

    with EnvVars({ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"


def test_already_created(hatch, config_file, helpers, temp_dir):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Environment `test` already exists
        """
    )


def test_default(hatch, config_file, helpers, temp_dir):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name


def test_matrix(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {"matrix": [{"version": ["9000", "42"]}]})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test.9000
        Checking dependencies
        Creating environment: test.42
        Checking dependencies
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test.9000": {"type": "virtual", "skip-install": True},
        "test.42": {"type": "virtual", "skip-install": True},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {"matrix": [{"version": ["9000", "42"]}]},
    }

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = sorted(storage_path.iterdir(), key=lambda d: d.name)
    assert len(env_dirs) == 2

    assert env_dirs[0].name == "test.42"
    assert env_dirs[1].name == "test.9000"


def test_incompatible_single(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project, "default", {"skip-install": True, "platforms": ["foo"], **project.config.envs["default"]}
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 1
    assert result.output == helpers.dedent(
        """
        Environment `test` is incompatible: unsupported platform
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
        "test": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
        "test": {},
    }

    env_data_path = data_path / "env" / "virtual"
    assert not env_data_path.is_dir()


def test_incompatible_matrix_full(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project, "default", {"skip-install": True, "platforms": ["foo"], **project.config.envs["default"]}
    )
    helpers.update_project_environment(project, "test", {"matrix": [{"version": ["9000", "42"]}]})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Skipped 2 incompatible environments:
        test.9000 -> unsupported platform
        test.42 -> unsupported platform
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
        "test.9000": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
        "test.42": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
        "test": {"matrix": [{"version": ["9000", "42"]}]},
    }

    env_data_path = data_path / "env" / "virtual"
    assert not env_data_path.is_dir()


def test_incompatible_matrix_partial(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})
    helpers.update_project_environment(
        project,
        "test",
        {
            "matrix": [{"version": ["9000", "42"]}],
            "overrides": {"matrix": {"version": {"platforms": [{"value": "foo", "if": ["9000"]}]}}},
        },
    )

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test.42
        Checking dependencies
        Skipped 1 incompatible environment:
        test.9000 -> unsupported platform
        """
    )

    project = Project(project_path)
    assert project.config.envs == {
        "default": {"type": "virtual", "skip-install": True},
        "test.9000": {"type": "virtual", "skip-install": True, "platforms": ["foo"]},
        "test.42": {"type": "virtual", "skip-install": True},
    }
    assert project.raw_config["tool"]["hatch"]["envs"] == {
        "default": {"type": "virtual", "skip-install": True},
        "test": {
            "matrix": [{"version": ["9000", "42"]}],
            "overrides": {"matrix": {"version": {"platforms": [{"value": "foo", "if": ["9000"]}]}}},
        },
    }

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    assert env_dirs[0].name == "test.42"


@pytest.mark.requires_internet
def test_install_project_default_dev_mode(
    hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements
):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 1
        assert requirements[0].lower() == f"-e {project_path.as_uri().lower()}"


@pytest.mark.requires_internet
def test_install_project_no_dev_mode(hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project, "default", {"dev-mode": False, "extra-dependencies": ["binary"], **project.config.envs["default"]}
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project
        Checking dependencies
        Syncing dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 2
        assert f"my-app @ {project_path.as_uri().lower()}" in [req.lower() for req in requirements]


@pytest.mark.requires_internet
def test_pre_install_commands(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {
            "pre-install-commands": ["python -c \"with open('test.txt', 'w') as f: f.write('content')\""],
            **project.config.envs["default"],
        },
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Running pre-installation commands
        Installing project in development mode
        Checking dependencies
        """
    )
    assert (project_path / "test.txt").is_file()


def test_pre_install_commands_error(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {"pre-install-commands": ['python -c "import sys;sys.exit(7)"'], **project.config.envs["default"]},
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 7
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Running pre-installation commands
        Failed with exit code: 7
        """
    )


@pytest.mark.requires_internet
def test_post_install_commands(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {
            "post-install-commands": ["python -c \"with open('test.txt', 'w') as f: f.write('content')\""],
            **project.config.envs["default"],
        },
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Running post-installation commands
        Checking dependencies
        """
    )
    assert (project_path / "test.txt").is_file()


@pytest.mark.requires_internet
def test_post_install_commands_error(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {"post-install-commands": ['python -c "import sys;sys.exit(7)"'], **project.config.envs["default"]},
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 7
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Running post-installation commands
        Failed with exit code: 7
        """
    )


@pytest.mark.requires_internet
def test_sync_dependencies_uv(hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {
            "dependencies": ["binary"],
            "post-install-commands": ["python -c \"with open('test.txt', 'w') as f: f.write('content')\""],
            **project.config.envs["default"],
        },
    )
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Running post-installation commands
        Checking dependencies
        Syncing dependencies
        """
    )
    assert (project_path / "test.txt").is_file()

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 2
        assert requirements[0].startswith("binary==")
        assert requirements[1].lower() == f"-e {project_path.as_uri().lower()}"


@pytest.mark.requires_internet
def test_sync_dependencies_pip(hatch, helpers, temp_dir, platform, extract_installed_requirements):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {
            "dependencies": ["binary"],
            "post-install-commands": ["python -c \"with open('test.txt', 'w') as f: f.write('content')\""],
            **project.config.envs["default"],
        },
    )
    helpers.update_project_environment(project, "test", {})

    with (
        project_path.as_cwd(),
        EnvVars({ConfigEnvVars.DATA: str(data_path)}, exclude=[get_env_var(plugin_name="virtual", option="uv_path")]),
    ):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Running post-installation commands
        Checking dependencies
        Syncing dependencies
        """
    )
    assert (project_path / "test.txt").is_file()

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"

    with VirtualEnv(env_path, platform):
        output = platform.run_command(["pip", "freeze"], check=True, capture_output=True).stdout.decode("utf-8")
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 2
        assert requirements[0].startswith("binary==")
        assert requirements[1].lower() == f"-e {str(project_path).lower()}"


@pytest.mark.requires_internet
def test_features(hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["project"]["optional-dependencies"] = {"foo": ["binary"]}
    project.save_config(config)
    helpers.update_project_environment(project, "default", {"features": ["foo"], **project.config.envs["default"]})
    helpers.update_project_environment(project, "test", {})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == "test"

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 2
        assert requirements[0].startswith("binary==")
        assert requirements[1].lower() == f"-e {project_path.as_uri().lower()}"


@pytest.mark.requires_internet
def test_sync_dynamic_dependencies(hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    for i in range(2):
        with temp_dir.as_cwd():
            result = hatch("new", f"{project_name}{i}")

        assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["project"].pop("dependencies")
    config["project"]["dynamic"].extend(("dependencies", "optional-dependencies"))
    config["tool"]["hatch"]["metadata"] = {"allow-direct-references": True, "hooks": {"custom": {}}}
    project.save_config(config)
    helpers.update_project_environment(
        project,
        "default",
        {
            "dependencies": ["my-app1 @ {root:uri}/../my-app1"],
            "features": ["foo"],
            "post-install-commands": ["python -c \"with open('test.txt', 'w') as f: f.write('content')\""],
            **project.config.envs["default"],
        },
    )
    helpers.update_project_environment(project, "test", {})

    build_script = project_path / DEFAULT_BUILD_SCRIPT
    build_script.write_text(
        helpers.dedent(
            """
            from hatchling.metadata.plugin.interface import MetadataHookInterface

            class CustomHook(MetadataHookInterface):
                def update(self, metadata):
                    metadata['dependencies'] = ['my-app0 @ {root:uri}/../my-app0']
                    metadata['optional-dependencies'] = {'foo': ['binary']}
            """
        )
    )

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "test")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: test
        Installing project in development mode
        Running post-installation commands
        Polling dependency state
        Creating environment: hatch-build
        Checking dependencies
        Syncing dependencies
        Inspecting build dependencies
        Checking dependencies
        Syncing dependencies
        """
    )
    assert (project_path / "test.txt").is_file()

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = sorted(storage_path.iterdir())
    assert [d.name for d in env_dirs] == ["hatch-build", "test"]

    env_path = env_dirs[1]

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 4
        assert requirements[0].startswith("binary==")
        assert requirements[1].lower() == f"-e {project_path.as_uri().lower()}"
        assert requirements[2].lower() == f"my-app0 @ {project_path.parent.as_uri().lower()}/my-app0"
        assert requirements[3].lower() == f"my-app1 @ {project_path.parent.as_uri().lower()}/my-app1"


@pytest.mark.requires_internet
def test_unknown_dynamic_feature(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    with temp_dir.as_cwd():
        result = hatch("new", f"{project_name}1")

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["build-system"]["requires"].append(f"my-app1 @ {path_to_uri(project_path).lower()}/../my-app1")
    config["project"]["dynamic"].append("optional-dependencies")
    config["tool"]["hatch"]["metadata"] = {"hooks": {"custom": {}}}
    project.save_config(config)
    helpers.update_project_environment(
        project,
        "default",
        {
            "features": ["foo"],
            "post-install-commands": ["python -c \"with open('test.txt', 'w') as f: f.write('content')\""],
            **project.config.envs["default"],
        },
    )
    helpers.update_project_environment(project, "test", {})

    build_script = project_path / DEFAULT_BUILD_SCRIPT
    build_script.write_text(
        helpers.dedent(
            """
            from hatchling.metadata.plugin.interface import MetadataHookInterface

            class CustomHook(MetadataHookInterface):
                def update(self, metadata):
                    metadata['optional-dependencies'] = {'bar': ['binary']}
            """
        )
    )

    with (
        project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}),
        pytest.raises(
            ValueError,
            match=(
                "Feature `foo` of field `tool.hatch.envs.test.features` is not defined in the dynamic "
                "field `project.optional-dependencies`"
            ),
        ),
    ):
        hatch("env", "create", "test")


def test_no_project_file(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    (project_path / "pyproject.toml").remove()

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name


def test_plugin_dependencies_unmet(hatch, config_file, helpers, temp_dir, mock_plugin_installation):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    dependency = os.urandom(16).hex()
    (project_path / DEFAULT_CONFIG_FILE).write_text(
        helpers.dedent(
            f"""
            [env]
            requires = ["{dependency}"]
            """
        )
    )

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Syncing environment plugin requirements
        Creating environment: default
        Checking dependencies
        """
    )
    helpers.assert_plugin_installation(mock_plugin_installation, [dependency])

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name


def test_plugin_dependencies_unmet_pyapp(
    hatch, config_file, helpers, temp_dir, mock_plugin_installation, mock_python_path
):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.PyApp"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-pyapp"
    data_path = temp_dir / "data"
    data_path.mkdir()

    dependency = os.urandom(16).hex()
    (project_path / DEFAULT_CONFIG_FILE).write_text(
        helpers.dedent(
            f"""
            [env]
            requires = ["{dependency}"]
            """
        )
    )

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    management_command = os.environ["PYAPP_COMMAND_NAME"]
    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path), "PYAPP": sys.executable}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Syncing environment plugin requirements
        Creating environment: default
        Checking dependencies
        """
    )
    # No `--python` may appear here, and the flags must reach the binary in
    # an order both `pip` and `uv` accept
    helpers.assert_plugin_installation(
        mock_plugin_installation,
        [dependency],
        app_command=[sys.executable, management_command],
    )
    # Dependencies must be resolved against the interpreter the binary
    # manages
    assert mock_python_path.call_count == 1
    assert mock_python_path.call_args.args[0] == [sys.executable, management_command, "python-path"]


@pytest.fixture(name="unmet_plugin_project")
def get_unmet_plugin_project(hatch, config_file, helpers, temp_dir_data):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    with temp_dir_data.as_cwd():
        result = hatch("new", "My.App")

    assert result.exit_code == 0, result.output

    project_path = temp_dir_data / "my-app"
    dependency = os.urandom(16).hex()
    (project_path / DEFAULT_CONFIG_FILE).write_text(f'[env]\nrequires = ["{dependency}"]\n')

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    return project_path, dependency


def test_plugin_dependencies_unmet_uv_package_missing(
    hatch, helpers, unmet_plugin_project, mock_plugin_installation, mock_uv_package_missing
):
    project_path, dependency = unmet_plugin_project

    with project_path.as_cwd():
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    helpers.assert_plugin_installation(mock_plugin_installation, [dependency], uv_bin=mock_uv_package_missing)


def test_plugin_dependencies_unmet_uv_package_preferred(
    hatch, helpers, unmet_plugin_project, mock_plugin_installation, mocker
):
    which = mocker.patch("shutil.which", wraps=shutil.which)
    project_path, dependency = unmet_plugin_project

    with project_path.as_cwd():
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert ("uv",) not in [call.args for call in which.call_args_list]
    helpers.assert_plugin_installation(mock_plugin_installation, [dependency])


def test_plugin_dependencies_unmet_uv_package_and_executable_missing(
    hatch, unmet_plugin_project, mock_plugin_installation, mocker
):
    mocker.patch.dict(sys.modules, {"uv": None})
    mocker.patch("shutil.which", return_value=None)
    project_path, _ = unmet_plugin_project

    with project_path.as_cwd(), pytest.raises(ModuleNotFoundError, match="uv"):
        hatch("env", "create")

    mock_plugin_installation.assert_not_called()


@pytest.mark.usefixtures("mock_plugin_installation")
def test_plugin_dependencies_met(hatch, config_file, helpers, temp_dir):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    dependency = "hatch"
    (project_path / DEFAULT_CONFIG_FILE).write_text(
        helpers.dedent(
            f"""
            [env]
            requires = ["{dependency}"]
            """
        )
    )

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name


@pytest.mark.usefixtures("mock_plugin_installation")
def test_plugin_dependencies_met_as_app(hatch, config_file, helpers, temp_dir):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    dependency = "hatch"
    (project_path / DEFAULT_CONFIG_FILE).write_text(
        helpers.dedent(
            f"""
            [env]
            requires = ["{dependency}"]
            """
        )
    )

    project = Project(project_path)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    with project_path.as_cwd(
        env_vars={ConfigEnvVars.DATA: str(data_path), "PYAPP": sys.executable, "PYAPP_COMMAND_NAME": "self"}
    ):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name


@pytest.mark.requires_internet
def test_no_compatible_python(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["project"]["requires-python"] = "==9000"
    project.save_config(config)

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 1, result.output
    assert result.output == helpers.dedent(
        """
        Environment `default` is incompatible: no compatible Python distribution available
        """
    )


def test_no_compatible_python_ok_if_not_installed(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["project"]["requires-python"] = "==9000"
    project.save_config(config)
    helpers.update_project_environment(project, "default", {"skip-install": True, **project.config.envs["default"]})

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name


@pytest.mark.requires_internet
def test_workspace(hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements):
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)
        assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    members = ["foo", "bar", "baz"]
    for member in members:
        with project_path.as_cwd():
            result = hatch("new", member)
            assert result.exit_code == 0, result.output

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {
            "workspace": {"members": [{"path": member} for member in members]},
            **project.config.envs["default"],
        },
    )

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Installing project in development mode
        Checking dependencies
        Syncing dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()

    project_data_path = env_data_path / project_path.name
    assert project_data_path.is_dir()

    storage_dirs = list(project_data_path.iterdir())
    assert len(storage_dirs) == 1

    storage_path = storage_dirs[0]
    assert len(storage_path.name) == 8

    env_dirs = list(storage_path.iterdir())
    assert len(env_dirs) == 1

    env_path = env_dirs[0]

    assert env_path.name == project_path.name

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        assert len(requirements) == 4
        assert requirements[0].lower() == f"-e {project_path.as_uri().lower()}/bar"
        assert requirements[1].lower() == f"-e {project_path.as_uri().lower()}/baz"
        assert requirements[2].lower() == f"-e {project_path.as_uri().lower()}/foo"
        assert requirements[3].lower() == f"-e {project_path.as_uri().lower()}"


@pytest.mark.requires_internet
def test_workspace_members_always_editable_with_dev_mode_false(
    hatch, helpers, temp_dir, platform, uv_on_path, extract_installed_requirements
):
    """Verify workspace members are always installed as editable even when dev-mode=false."""
    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)
        assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    # Create workspace members
    members = ["member-a", "member-b"]
    for member in members:
        with project_path.as_cwd():
            result = hatch("new", member)
            assert result.exit_code == 0, result.output

    project = Project(project_path)
    helpers.update_project_environment(
        project,
        "default",
        {
            "dev-mode": False,
            "workspace": {"members": members},
            **project.config.envs["default"],
        },
    )

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create", "default")

    assert result.exit_code == 0, result.output

    env_data_path = data_path / "env" / "virtual"
    project_data_path = env_data_path / project_path.name
    storage_dirs = list(project_data_path.iterdir())
    storage_path = storage_dirs[0]
    env_dirs = list(storage_path.iterdir())
    env_path = env_dirs[0]

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())

        # Find project and member requirements - be more precise
        my_app_reqs = [
            r
            for r in requirements
            if (r.lower().startswith("-e file:") and r.lower().endswith("/my-app"))
            or (r.lower().startswith("my-app @") and "/member-" not in r.lower())
        ]
        member_a_reqs = [r for r in requirements if "member-a" in r.lower() and "/member-a" in r.lower()]
        member_b_reqs = [r for r in requirements if "member-b" in r.lower() and "/member-b" in r.lower()]

        assert len(my_app_reqs) == 1, f"Expected 1 my-app requirement, got {len(my_app_reqs)}: {my_app_reqs}"
        assert len(member_a_reqs) == 1, f"Expected 1 member-a requirement, got {len(member_a_reqs)}: {member_a_reqs}"
        assert len(member_b_reqs) == 1, f"Expected 1 member-b requirement, got {len(member_b_reqs)}: {member_b_reqs}"

        my_app_req = my_app_reqs[0]
        member_a_req = member_a_reqs[0]
        member_b_req = member_b_reqs[0]

        # Project should NOT be editable (dev-mode=false)
        assert not my_app_req.lower().startswith("-e"), f"Project should not be editable: {my_app_req}"
        assert my_app_req.lower().startswith("my-app @"), f"Project should be non-editable install: {my_app_req}"

        # Workspace members MUST be editable (always)
        assert member_a_req.lower().startswith("-e"), f"Member A should be editable: {member_a_req}"
        assert member_b_req.lower().startswith("-e"), f"Member B should be editable: {member_b_req}"


@pytest.mark.requires_internet
def test_requires_hatch_satisfied(hatch, helpers, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["tool"]["hatch"]["requires-hatch"] = ">=0"
    project.save_config(config)

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert result.output == helpers.dedent(
        """
        Creating environment: default
        Installing project in development mode
        Checking dependencies
        """
    )

    env_data_path = data_path / "env" / "virtual"
    assert env_data_path.is_dir()


def test_requires_hatch_not_satisfied(hatch, temp_dir, config_file):
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    project_name = "My.App"

    with temp_dir.as_cwd():
        result = hatch("new", project_name)

    assert result.exit_code == 0, result.output

    project_path = temp_dir / "my-app"
    data_path = temp_dir / "data"
    data_path.mkdir()

    project = Project(project_path)
    config = dict(project.raw_config)
    config["tool"]["hatch"]["requires-hatch"] = ">999"
    project.save_config(config)

    with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 1, result.output
    assert ">999" in result.output


def test_sources_path_project_dependency(
    hatch,
    helpers,
    temp_dir,
    config_file,
    platform,
    uv_on_path,
    extract_installed_requirements,
):
    """Path sources for project.dependencies must apply during env create.

    Source-redirected project deps are installed before the editable project so
    pip can resolve them locally. Without that, pip searches indexes and fails
    with ``No matching distribution found`` for private packages.
    """
    config_file.model.template.plugins["default"]["tests"] = False
    config_file.save()

    packages = temp_dir / "packages"
    foo_path = packages / "foo"
    (foo_path / "src" / "foo").ensure_dir_exists()
    (foo_path / "src" / "foo" / "__init__.py").write_text("VALUE = 1\n")
    (foo_path / "pyproject.toml").write_text(
        helpers.dedent(
            """
            [build-system]
            requires = ["hatchling"]
            build-backend = "hatchling.build"

            [project]
            name = "foo"
            version = "0.1.0"
            requires-python = ">=3.9"

            [tool.hatch.build.targets.wheel]
            packages = ["src/foo"]
            """
        )
    )

    bar_path = packages / "bar"
    (bar_path / "src" / "bar").ensure_dir_exists()
    (bar_path / "src" / "bar" / "__init__.py").write_text("from foo import VALUE\n")
    (bar_path / "pyproject.toml").write_text(
        helpers.dedent(
            """
            [build-system]
            requires = ["hatchling"]
            build-backend = "hatchling.build"

            [project]
            name = "bar"
            version = "0.1.0"
            requires-python = ">=3.9"
            dependencies = ["foo==0.1.0"]

            [tool.hatch.build.targets.wheel]
            packages = ["src/bar"]

            [tool.hatch.envs.default]
            path = ".venv"

            [tool.hatch.envs.default.sources]
            foo = { path = "../foo", editable = true }
            """
        )
    )

    data_path = temp_dir / "data"
    data_path.mkdir()

    with bar_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
        result = hatch("env", "create")

    assert result.exit_code == 0, result.output
    assert "Creating environment: default" in result.output
    assert "Installing project in development mode" in result.output

    env_path = bar_path / ".venv"
    assert env_path.is_dir()

    with UVVirtualEnv(env_path, platform):
        output = platform.run_command([uv_on_path, "pip", "freeze"], check=True, capture_output=True).stdout.decode(
            "utf-8"
        )
        requirements = extract_installed_requirements(output.splitlines())
        assert any(
            req.lower().startswith("foo")
            or "foo@" in req.lower()
            or req.lower().startswith("-e ")
            for req in requirements
        )
        assert any("bar" in req.lower() for req in requirements)

        platform.run_command(["python", "-c", "import foo, bar; assert foo.VALUE == 1"], check=True)
