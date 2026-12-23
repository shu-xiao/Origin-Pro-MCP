"""origin-pro-connect edits other apps' settings files, so it must be careful."""
import json

import pytest

from origin_pro_mcp import connect


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.delenv("CODEX_HOME", raising=False)
    monkeypatch.setattr(connect.Path, "home", lambda: tmp_path)
    return tmp_path


def _backup(path):
    return path.with_name(path.name + ".before-origin-pro")


@pytest.mark.parametrize("app", connect.APPS)
def test_new_file_then_second_run_changes_nothing(app):
    path = connect.APPS[app][0]()
    assert "Added" in connect.connect(app)
    first = path.read_bytes()
    assert "already" in connect.connect(app)
    assert path.read_bytes() == first
    assert not _backup(path).exists()


def test_codex_keeps_the_rest_of_the_file():
    path = connect.codex_path()
    path.parent.mkdir()
    old = '# mine\nmodel = "x"\n\n[mcp_servers.other]\ncommand = "npx"\n'
    path.write_text(old, encoding="utf-8")
    connect.connect("codex")
    text = path.read_text(encoding="utf-8")
    assert text == old + "\n" + connect.CODEX_ENTRY
    assert _backup(path).read_text(encoding="utf-8") == old
    if connect.tomllib:
        servers = connect.tomllib.loads(text)["mcp_servers"]
        assert servers["other"] == {"command": "npx"}
        assert servers["origin-pro"]["args"] == connect.ARGS


def test_antigravity_keeps_other_servers():
    path = connect.antigravity_path()
    path.parent.mkdir(parents=True)
    path.write_text('\ufeff{"mcpServers": {"圖": {"serverUrl": "u"}}, "k": 1}',
                    encoding="utf-8")
    connect.connect("antigravity")
    config = json.loads(path.read_text(encoding="utf-8"))
    assert config == {"k": 1, "mcpServers": {
        "圖": {"serverUrl": "u"},
        "origin-pro": {"command": "uvx", "args": connect.ARGS}}}


@pytest.mark.parametrize("app, bad", [
    ("antigravity", "{ // comment\n}"), ("antigravity", "[]"),
    ("antigravity", '{"mcpServers": []}'),
    pytest.param("codex", "a = = 1", marks=pytest.mark.skipif(
        connect.tomllib is None, reason="needs tomllib")),
    pytest.param("codex", 'mcp_servers = { a = { command = "b" } }',
                 marks=pytest.mark.skipif(
                     connect.tomllib is None, reason="needs tomllib")),
])
def test_unreadable_file_is_left_alone(app, bad, capsys):
    path = connect.APPS[app][0]()
    path.parent.mkdir(parents=True)
    path.write_text(bad, encoding="utf-8")
    assert connect.main([app]) == 1
    assert path.read_text(encoding="utf-8") == bad
    assert "Nothing was changed" in capsys.readouterr().err


def test_codex_home_and_usage(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "c"))
    assert connect.main(["codex"]) == 0
    assert (tmp_path / "c" / "config.toml").exists()
    assert connect.main([]) == 2
