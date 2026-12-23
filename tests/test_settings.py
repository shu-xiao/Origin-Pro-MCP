"""The per-computer settings file."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from origin_pro_mcp import app, daemon, settings

ROOTS = "ORIGIN_PRO_MCP_ALLOWED_ROOTS"
AUTOSAVE = "ORIGIN_PRO_MCP_AUTOSAVE"


@pytest.fixture
def settings_file(monkeypatch, tmp_path):
    path = tmp_path / "settings.json"
    monkeypatch.setattr(settings, "settings_path", lambda: str(path))
    # setenv first, so monkeypatch also undoes what load_settings adds.
    for name in (ROOTS, AUTOSAVE):
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)
    return path


def test_no_file_changes_nothing(settings_file):
    before = dict(os.environ)
    settings.load_settings()
    assert dict(os.environ) == before


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_file_fills_unset_variables(settings_file, encoding):
    settings_file.write_text(json.dumps({ROOTS: "C:\\a;C:\\資料"}), encoding=encoding)
    settings.load_settings()
    assert os.environ[ROOTS] == "C:\\a;C:\\資料"


def test_environment_wins(settings_file, monkeypatch):
    monkeypatch.setenv(AUTOSAVE, "on")
    settings_file.write_text(json.dumps({AUTOSAVE: "off"}), encoding="utf-8")
    settings.load_settings()
    assert os.environ[AUTOSAVE] == "on"


@pytest.mark.parametrize("text", [
    '{"ORIGIN_PRO_MCP_ALLOWED_ROOTS": "C:\\Users"}',  # single backslash
    '[]', '', '{"PATH": "x"}', '{"ORIGIN_PRO_MCP_AUTOSAVE": false}',
])
def test_unusable_file_stops_the_program(settings_file, text):
    settings_file.write_text(text, encoding="utf-8")
    with pytest.raises(SystemExit) as stop:
        settings.load_settings()
    assert str(settings_file) in str(stop.value)


def test_server_and_daemon_load_it_before_starting(settings_file, monkeypatch):
    settings_file.write_text("broken", encoding="utf-8")
    monkeypatch.delenv("ORIGIN_PRO_MCP_REQUIRE_WINDOWS", raising=False)
    for entry in (app.main, daemon.main):
        with pytest.raises(SystemExit):
            entry()


def test_real_path_is_in_the_user_profile(tmp_path):
    folder = tmp_path / ".origin-pro-mcp"
    folder.mkdir()
    (folder / "settings.json").write_text(json.dumps({ROOTS: "C:\\only"}))
    env = {**os.environ, "USERPROFILE": str(tmp_path),
           "PYTHONPATH": str(Path(settings.__file__).parents[1])}
    env.pop(ROOTS, None)
    code = ("import os; from origin_pro_mcp.settings import load_settings; "
            f"load_settings(); print(os.environ['{ROOTS}'])")
    done = subprocess.run([sys.executable, "-c", code], env=env,
                          capture_output=True, text=True, timeout=60)
    assert done.stdout.strip() == "C:\\only", done.stderr
