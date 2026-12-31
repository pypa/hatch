import subprocess
from contextlib import nullcontext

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


def _uv_locker_environment(isolation, isolated_data_dir, platform, global_application):
    config = {"project": {"name": "my_app", "version": "0.0.1"}}
    project = Project(isolation, config=config)

    return VirtualEnvironment(
        isolation,
        project.metadata,
        "default",
        {"installer": "uv", **project.config.envs["default"]},
        {},
        isolated_data_dir,
        isolated_data_dir,
        platform,
        0,
        global_application,
    )


def test_uv_locker_install_matches_lock_dry_run_is_not_quiet(
    isolation, isolated_data_dir, platform, global_application, uv_on_path
):
    environment = _uv_locker_environment(isolation, isolated_data_dir, platform, global_application)

    cmd = environment.uv_pip_sync_command(Path("lock.txt"), dry_run=True)
    assert "--dry-run" in cmd
    assert not [part for part in cmd if part.startswith("-q")]


def test_uv_locker_install_matches_lock_pending_changes(
    isolation, isolated_data_dir, platform, global_application, uv_on_path, mocker
):
    environment = _uv_locker_environment(isolation, isolated_data_dir, platform, global_application)
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=b"",
        stderr=b"Resolved 1 package\nWould uninstall 1 package\nWould install 1 package\n",
    )
    mocker.patch.object(environment.platform, "run_command", return_value=completed)

    assert UvLocker.install_matches_lock(environment, Path("lock.txt")) is False


def test_uv_locker_install_matches_lock_pending_changes_on_stdout(
    isolation, isolated_data_dir, platform, global_application, uv_on_path, mocker
):
    environment = _uv_locker_environment(isolation, isolated_data_dir, platform, global_application)
    completed = subprocess.CompletedProcess(args=[], returncode=0, stdout=b"Would remove 2 packages\n", stderr=b"")
    mocker.patch.object(environment.platform, "run_command", return_value=completed)

    assert UvLocker.install_matches_lock(environment, Path("lock.txt")) is False


def test_uv_locker_install_matches_lock_no_changes(
    isolation, isolated_data_dir, platform, global_application, uv_on_path, mocker
):
    environment = _uv_locker_environment(isolation, isolated_data_dir, platform, global_application)
    completed = subprocess.CompletedProcess(
        args=[],
        returncode=0,
        stdout=b"",
        stderr=b"Resolved 1 package\nChecked 1 package\nWould make no changes\n",
    )
    mocker.patch.object(environment.platform, "run_command", return_value=completed)

    assert UvLocker.install_matches_lock(environment, Path("lock.txt")) is True


def test_uv_locker_install_matches_lock_failure(
    isolation, isolated_data_dir, platform, global_application, uv_on_path, mocker
):
    environment = _uv_locker_environment(isolation, isolated_data_dir, platform, global_application)
    completed = subprocess.CompletedProcess(args=[], returncode=2, stdout=b"", stderr=b"error: boom\n")
    mocker.patch.object(environment.platform, "run_command", return_value=completed)

    assert UvLocker.install_matches_lock(environment, Path("lock.txt")) is False
