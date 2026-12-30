from __future__ import annotations

import pytest

from hatch.config.constants import ConfigEnvVars
from hatch.env.internal import get_internal_env_config
from hatch.utils.toml import load_toml_data


class TestDefaults:
    def test_pyrefly_dependency_lower_bound(self):
        dependencies = get_internal_env_config()["hatch-check-types"]["dependencies"]
        assert [dependency for dependency in dependencies if dependency.startswith("pyrefly")] == ["pyrefly>=1.0.0"]

    def test_check(self, hatch, temp_dir, config_file, env_run):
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
            result = hatch("check", "types")

        assert result.exit_code == 0, result.output
        assert not result.output

        # Pyrefly adds --config with auto-generated config path
        assert len(env_run.call_args_list) == 1
        command = env_run.call_args_list[0].args[0]
        assert command.startswith("pyrefly check --config ")

    def test_summarize(self, hatch, temp_dir, config_file, env_run):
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
            result = hatch("check", "types", "--summarize")

        assert result.exit_code == 0, result.output
        assert not result.output

        assert len(env_run.call_args_list) == 1
        command = env_run.call_args_list[0].args[0]
        assert command.startswith("pyrefly check --config ")
        assert "--summarize-errors" in command

    def test_cover(self, hatch, temp_dir, config_file, env_run):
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
            result = hatch("check", "types", "--cover")

        assert result.exit_code == 0, result.output
        assert not result.output

        assert len(env_run.call_args_list) == 1
        command = env_run.call_args_list[0].args[0]
        assert command.startswith("pyrefly report --config ")


class TestArguments:
    def test_forwarding(self, hatch, temp_dir, config_file, env_run):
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
            result = hatch("check", "types", "--", "--foo", "bar")

        assert result.exit_code == 0, result.output
        assert not result.output

        assert len(env_run.call_args_list) == 1
        command = env_run.call_args_list[0].args[0]
        assert command.startswith("pyrefly check --config ")
        assert "--foo bar" in command


class TestGeneratedConfig:
    @pytest.mark.usefixtures("env_run")
    def test_valid_toml_with_absolute_paths(self, hatch, temp_dir, config_file):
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
            result = hatch("check", "types")

        assert result.exit_code == 0, result.output

        config_files = list(data_path.rglob("pyrefly.toml"))
        assert len(config_files) == 1

        # Parsing must succeed even when the project root is an absolute Windows path;
        # raw backslashes would be invalid TOML escape sequences.
        config = load_toml_data(config_files[0].read_text())
        assert config["project-includes"] == [f"{project_path.as_posix()}/src/my_app"]
        assert config["search-path"] == [f"{project_path.as_posix()}/src"]
        assert config["preset"] == "legacy"
        assert config["disable-search-path-heuristics"] is True


class TestExistingConfig:
    @pytest.mark.usefixtures("env_run")
    def test_existing_pyrefly_toml_skips_internal_config(self, hatch, temp_dir, config_file, env_run):
        config_file.model.template.plugins["default"]["tests"] = False
        config_file.save()

        project_name = "My.App"

        with temp_dir.as_cwd():
            result = hatch("new", project_name)

        assert result.exit_code == 0, result.output

        project_path = temp_dir / "my-app"
        data_path = temp_dir / "data"
        data_path.mkdir()

        (project_path / "pyrefly.toml").write_text('project_includes = ["."]\n')

        with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
            result = hatch("check", "types")

        assert result.exit_code == 0, result.output

        assert len(env_run.call_args_list) == 1
        command = env_run.call_args_list[0].args[0]
        assert "pyrefly check" in command
        assert "--config" not in command

    @pytest.mark.usefixtures("env_run")
    def test_existing_pyproject_with_pyrefly_section_skips_internal_config(self, hatch, temp_dir, config_file, env_run):
        config_file.model.template.plugins["default"]["tests"] = False
        config_file.save()

        project_name = "My.App"

        with temp_dir.as_cwd():
            result = hatch("new", project_name)

        assert result.exit_code == 0, result.output

        project_path = temp_dir / "my-app"
        data_path = temp_dir / "data"
        data_path.mkdir()

        pyproject = project_path / "pyproject.toml"
        pyproject.write_text(pyproject.read_text() + "\n[tool.pyrefly]\n")

        with project_path.as_cwd(env_vars={ConfigEnvVars.DATA: str(data_path)}):
            result = hatch("check", "types")

        assert result.exit_code == 0, result.output

        assert len(env_run.call_args_list) == 1
        command = env_run.call_args_list[0].args[0]
        assert "pyrefly check" in command
        assert "--config" not in command
