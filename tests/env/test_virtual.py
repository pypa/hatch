from contextlib import nullcontext

import pytest

from hatch.env.lock import LockerUnsupportedError
from hatch.env.lockers.pip import PipLocker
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


def _pip_locker_environment(isolation, isolated_data_dir, platform, global_application):
    config = {"project": {"name": "my_app", "version": "0.0.1"}}
    project = Project(isolation, config=config)
    return VirtualEnvironment(
        isolation,
        project.metadata,
        "default",
        project.config.envs["default"],
        {},
        isolated_data_dir,
        isolated_data_dir,
        platform,
        0,
        global_application,
    )


def test_pip_locker_lock_upgrade_does_not_pass_unsupported_flag(
    isolation, isolated_data_dir, platform, global_application, mocker
):
    environment = _pip_locker_environment(isolation, isolated_data_dir, platform, global_application)
    mocker.patch.object(environment, "command_context", return_value=nullcontext())
    mock_check = mocker.patch.object(environment.platform, "check_command")

    PipLocker.generate(environment, ["requests"], Path("lock.txt"), upgrade=True)

    assert mock_check.called
    cmd = mock_check.call_args[0][0]
    assert cmd[:4] == ["python", "-u", "-m", "pip"]
    assert "lock" in cmd
    assert "--upgrade" not in cmd
    assert "--upgrade-package" not in cmd


def test_pip_locker_upgrade_specific_packages_unsupported(
    isolation, isolated_data_dir, platform, global_application, mocker
):
    environment = _pip_locker_environment(isolation, isolated_data_dir, platform, global_application)
    mocker.patch.object(environment, "command_context", return_value=nullcontext())
    mock_check = mocker.patch.object(environment.platform, "check_command")

    with pytest.raises(LockerUnsupportedError, match="does not support upgrading specific packages"):
        PipLocker.generate(environment, ["requests"], Path("lock.txt"), upgrade_packages=("requests",))

    assert not mock_check.called
