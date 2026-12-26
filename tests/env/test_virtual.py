from contextlib import nullcontext

import pytest

from hatch.env.lockers.uv import UvLocker
from hatch.env.virtual import VirtualEnvironment
from hatch.project.core import Project
from hatch.utils.fs import Path


def test_uv_pip_sync_command_python(isolation, isolated_data_dir, platform, global_application):
    config = {"project": {"name": "my_app", "version": "0.0.1"}}
    project = Project(isolation, config=config)
    environment = VirtualEnvironment(
        isolation,
        project.metadata,
        "default",
        {"python": "3.14t", **project.config.envs["default"]},
        {},
        isolated_data_dir,
        isolated_data_dir,
        platform,
        0,
        global_application,
    )
    cmd = environment.uv_pip_sync_command(Path("lock.txt"))
    assert "--python" in cmd
    assert cmd[cmd.index("--python") + 1] == "3.14t"
    assert "--python-version" not in cmd


def test_uv_locker_lock_command_python(isolation, isolated_data_dir, platform, global_application, mocker):
    config = {"project": {"name": "my_app", "version": "0.0.1"}}
    project = Project(isolation, config=config)
    environment = VirtualEnvironment(
        isolation,
        project.metadata,
        "default",
        {"python": "3.14t", **project.config.envs["default"]},
        {},
        isolated_data_dir,
        isolated_data_dir,
        platform,
        0,
        global_application,
    )
    mocker.patch.object(environment, "command_context", return_value=nullcontext())
    mock_check = mocker.patch.object(environment.platform, "check_command")
    UvLocker.generate(environment, [], Path("lock.txt"))
    assert mock_check.called
    cmd = mock_check.call_args[0][0]
    assert "--python" in cmd
    assert cmd[cmd.index("--python") + 1] == "3.14t"
    assert "--python-version" not in cmd


@pytest.mark.parametrize(
    ("selector", "requires_python", "custom_version", "compatible"),
    [
        ("3.10", "==3.10.22", None, True),
        ("3.10", ">=3.10.16", None, True),
        ("3.10", ">=3.10.23", None, False),
        ("3.10", "<3.10.16", None, False),
        ("pypy3.10", ">=3.10,<3.11", None, True),
        ("3.10", ">=3.10,<3.11", "9000.42", True),
    ],
)
def test_available_distribution_patch_version(
    isolation,
    isolated_data_dir,
    platform,
    global_application,
    mocker,
    monkeypatch,
    selector,
    requires_python,
    custom_version,
    compatible,
):
    from hatch.python.resolve import CPythonStandaloneDistribution, PyPyOfficialDistribution

    config = {"project": {"name": "my_app", "version": "0.0.1", "requires-python": requires_python}}
    project = Project(isolation, config=config)
    environment = VirtualEnvironment(
        isolation,
        project.metadata,
        "default",
        {"python": selector, **project.config.envs["default"]},
        {},
        isolated_data_dir,
        isolated_data_dir,
        platform,
        0,
        global_application,
    )
    if selector.startswith("pypy"):
        distribution = PyPyOfficialDistribution(
            selector, "https://downloads.python.org/pypy/pypy3.10-v7.3.12-aarch64.tar.bz2"
        )
    else:
        distribution = CPythonStandaloneDistribution(
            selector,
            "https://github.com/astral-sh/python-build-standalone/releases/download/20261009/"
            "cpython-3.10.22%2B20261009-x86_64_v4-unknown-linux-gnu-install_only_stripped.tar.gz",
        )
    monkeypatch.delenv("HATCH_PYTHON", raising=False)
    monkeypatch.delenv("HATCH_PYTHON_CUSTOM_SOURCE_3_10", raising=False)
    monkeypatch.delenv("HATCH_PYTHON_CUSTOM_VERSION_3_10", raising=False)
    if custom_version is not None:
        monkeypatch.setenv("HATCH_PYTHON_CUSTOM_VERSION_3_10", custom_version)

    mocker.patch("hatch.python.resolve.get_compatible_distributions", return_value={selector: distribution})
    mocker.patch.object(environment.python_manager, "get_installed", return_value={})
    mocker.patch.object(environment, "_find_existing_interpreter", return_value=None)
    if compatible:
        environment.check_compatibility()
    else:
        with pytest.raises(OSError, match="cannot locate Python: 3.10"):
            environment.check_compatibility()


@pytest.mark.parametrize(
    (
        "selector",
        "custom_selector",
        "custom_source",
        "custom_version",
        "requires_python",
        "compatible",
        "implicit",
        "variant_available",
    ),
    [
        ("3.14t", "3.14", True, True, ">=3.14.1", True, False, True),
        ("3.14t", "3.14", True, True, "<3.14.1", False, False, True),
        ("3.14t", "3.14", True, False, ">=3.14.1", True, False, True),
        ("3.14t", "3.14", False, True, ">=3.14.1", True, False, True),
        ("3.14t", "3.14t", True, False, ">=3.14,<3.15", True, False, True),
        ("3.14t", "3.14t", False, True, ">=3.14,<3.15", True, False, True),
        ("3.14t", "3.14t", True, True, ">=3.14.1", False, False, True),
        ("3.14", "3.14", True, False, ">=3.14,<3.15", True, False, True),
        ("3.14", "3.14t", True, True, ">=3.14.1", True, False, True),
        ("3.14", "3.14t", True, True, "<3.14.1", False, False, True),
        ("3.14t", "3.14", True, True, "==3.14.10", True, True, True),
        ("3.14t", "3.14", True, True, ">=3.14,<3.14.1", True, True, True),
        ("3.14t", "3.14", True, True, "==3.14.10", True, False, True),
        ("3.14t", "3.14", True, True, "==3.14.10", False, False, False),
        ("3.14t", "3.14", True, True, ">=3.14,<3.15", True, True, False),
    ],
)
def test_available_distribution_custom_selector(
    isolation,
    isolated_data_dir,
    platform,
    global_application,
    mocker,
    monkeypatch,
    selector,
    custom_selector,
    custom_source,
    custom_version,
    requires_python,
    compatible,
    implicit,
    variant_available,
):
    from hatch.config.constants import PythonEnvVars
    from hatch.errors import PythonDistributionResolutionError
    from hatch.python.resolve import CPythonStandaloneDistribution, custom_env_var

    config = {"project": {"name": "my_app", "version": "0.0.1", "requires-python": requires_python}}
    project = Project(isolation, config=config)
    environment = VirtualEnvironment(
        isolation,
        project.metadata,
        "default",
        {"python": "" if implicit else selector, **project.config.envs["default"]},
        {},
        isolated_data_dir,
        isolated_data_dir,
        platform,
        0,
        global_application,
    )

    base_url = "https://github.com/astral-sh/python-build-standalone/releases/download/20261026/"
    ordinary = CPythonStandaloneDistribution(
        "3.14", base_url + "cpython-3.14.10%2B20261026-aarch64-unknown-linux-gnu-install_only_stripped.tar.gz"
    )
    threaded = CPythonStandaloneDistribution(
        "3.14t",
        base_url + "cpython-3.14.10%2B20261026-aarch64-unknown-linux-gnu-freethreaded-install_only_stripped.tar.gz",
    )
    monkeypatch.delenv("HATCH_PYTHON", raising=False)
    for name in ("3.14", "3.14t"):
        monkeypatch.delenv(custom_env_var(PythonEnvVars.CUSTOM_SOURCE_PREFIX, name), raising=False)
        monkeypatch.delenv(custom_env_var(PythonEnvVars.CUSTOM_VERSION_PREFIX, name), raising=False)
    if custom_source:
        # Deliberately not an official CPython filename; never download it.
        monkeypatch.setenv(
            custom_env_var(PythonEnvVars.CUSTOM_SOURCE_PREFIX, custom_selector),
            "https://example.invalid/custom-archive.tar.gz",
        )
    if custom_version:
        monkeypatch.setenv(custom_env_var(PythonEnvVars.CUSTOM_VERSION_PREFIX, custom_selector), "9000.42")

    mocker.patch("hatch.python.resolve.get_compatible_distributions", return_value={"3.14": ordinary})

    def resolve(name):
        if name == "3.14t" and not variant_available:
            message = "free-threaded archive unavailable"
            raise PythonDistributionResolutionError(message)
        return {"3.14": ordinary, "3.14t": threaded}[name]

    mocker.patch("hatch.python.resolve.get_distribution", side_effect=resolve)
    if implicit:
        mocker.patch.object(environment, "_preferred_python_version", selector)
    mocker.patch.object(environment.python_manager, "get_installed", return_value={})
    mocker.patch.object(environment, "_find_existing_interpreter", return_value=None)
    if compatible:
        environment.check_compatibility()
        if implicit:
            install = mocker.patch.object(
                environment.python_manager, "install", return_value=mocker.Mock(python_path=isolation / "python")
            )
            assert environment.parent_python == str(isolation / "python")
            install.assert_called_once_with("3.14t" if requires_python == "==3.14.10" else "3.14")
    else:
        with pytest.raises(OSError, match=f"cannot locate Python: {selector}"):
            environment.check_compatibility()
