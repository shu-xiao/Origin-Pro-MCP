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
    assert "now set up" in connect.connect(app)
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


@pytest.mark.parametrize("app", connect.APPS)
def test_running_a_newer_setup_moves_the_entry_to_its_version(app):
    path = connect.APPS[app][0]()
    connect.connect(app)
    new = path.read_text(encoding="utf-8")
    old = new.replace(connect.SOURCE, connect.SOURCE.partition("/refs/")[0] + "/refs/heads/main.zip")
    assert old != new
    path.write_text(old, encoding="utf-8")
    connect.connect(app)
    assert path.read_text(encoding="utf-8") == new
    assert _backup(path).read_text(encoding="utf-8") == old


@pytest.fixture
def settings_file(tmp_path, monkeypatch):
    path = tmp_path / ".origin-pro-mcp" / "settings.json"
    monkeypatch.setattr(connect, "settings_path", lambda: str(path))
    monkeypatch.setattr(connect, "_documents", lambda: tmp_path / "Documents")
    return path


def test_folder_choice_is_saved_with_the_other_settings(settings_file, tmp_path):
    settings_file.parent.mkdir()
    settings_file.write_text('{"ORIGIN_PRO_MCP_VISIBLE": "0"}', encoding="utf-8")
    folder = tmp_path / "\u5716 data"
    answers = iter(["relative", f"{tmp_path};x", f'"{folder}"'])
    connect.choose_folder(lambda _prompt: next(answers))
    assert folder.is_dir()
    assert json.loads(settings_file.read_text(encoding="utf-8")) == {
        "ORIGIN_PRO_MCP_VISIBLE": "0", "ORIGIN_PRO_MCP_ALLOWED_ROOTS": str(folder)}


def test_enter_uses_a_folder_in_documents_and_is_asked_once(settings_file, tmp_path):
    connect.choose_folder(lambda _prompt: "")
    saved = settings_file.read_text(encoding="utf-8")
    folder = tmp_path / "Documents" / "Origin MCP"
    assert json.loads(saved) == {"ORIGIN_PRO_MCP_ALLOWED_ROOTS": str(folder)}
    assert folder.is_dir()
    assert str(folder) in connect.choose_folder(lambda _prompt: pytest.fail("asked again"))
    assert settings_file.read_text(encoding="utf-8") == saved


def test_folder_leaves_a_broken_settings_file_alone(settings_file, capsys):
    settings_file.parent.mkdir()
    settings_file.write_text("{", encoding="utf-8")
    assert connect.main(["folder"]) == 1
    assert settings_file.read_text(encoding="utf-8") == "{"
    assert "Nothing was changed" in capsys.readouterr().err


def test_documents_folder_is_a_full_path():
    assert connect._documents().is_absolute()
