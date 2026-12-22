import sys

from hatch.utils.env import PythonInfo
from hatch.utils.platform import Platform


def test_sys_path_non_ascii(temp_dir, monkeypatch):
    path = temp_dir / "测试"
    path.mkdir()
    monkeypatch.setenv("PYTHONPATH", str(path))
    # A pipe whose encoding can't represent the path, like the ANSI code page on Windows
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")

    python_info = PythonInfo(Platform(), executable=sys.executable)

    assert str(path) in python_info.sys_path
