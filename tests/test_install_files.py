"""The README's install buttons and files all start the same server."""
import base64
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

from origin_pro_mcp import connect

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'(?m)^version = "(.+)"', (ROOT / "pyproject.toml").read_text())[1]
SOURCE = f"https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v{VERSION}.zip"
ARGS = ["--quiet", "--from", SOURCE, "origin-pro-mcp"]
APPS = ("codex", "antigravity")


def _query(link):
    return {k: v[0] for k, v in parse_qs(urlsplit(link).query).items()}


@pytest.mark.parametrize("suffix", ["", ".zh-TW"])
def test_install_buttons(suffix):
    text = "".join((ROOT / f"{name}{suffix}.md").read_text(encoding="utf-8")
                   for name in ("README", "docs/GUIDE"))
    links = {urlsplit(u).netloc: _query(u)
             for u in re.findall(r"\]\((https://[^)\s]+\?[^)\s]+)\)", text)}
    links.pop("img.shields.io", None)
    for app in APPS:
        assert f"/raw/main/install/setup-{app}.zip)" in text
    vscode = links.pop("insiders.vscode.dev")["url"]
    configs = [json.loads(unquote(vscode.removeprefix("vscode:mcp/install?")))]
    assert configs[0].pop("name") == "origin-pro"
    for host in ("cursor.com", "lmstudio.ai"):
        query = links.pop(host)
        assert query["name"] == "origin-pro"
        configs.append(json.loads(base64.b64decode(query["config"])))
    configs.append(json.loads(links.pop("kiro.dev")["config"]))
    assert not links
    assert configs == [{"command": "uvx", "args": ARGS}] * 4


def test_claude_desktop_bundle_matches_its_source():
    folder = ROOT / "install" / "mcpb"
    with zipfile.ZipFile(ROOT / "install" / "origin-pro.mcpb") as bundle:
        packed = {n: bundle.read(n).decode("utf-8").replace("\r\n", "\n")
                  for n in bundle.namelist() if not n.endswith("/")}
    source = {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8")
              for p in folder.rglob("*") if p.is_file()}
    assert packed == source, "rebuild it: python install/set_version.py <version>"
    manifest = json.loads(source["manifest.json"])
    assert manifest["version"] == VERSION
    assert manifest["server"]["mcp_config"] == {
        "command": "uv", "args": ["tool", "run", *ARGS],
        "env": {"ORIGIN_PRO_MCP_ALLOWED_ROOTS": "${user_config.output_folder}"}}
    # Without a value the write limit would be off.
    assert manifest["user_config"]["output_folder"]["required"] is True
    assert SOURCE in source["pyproject.toml"]


def test_connect_command_uses_the_same_server():
    assert (connect.COMMAND, connect.ARGS) == ("uvx", ARGS)
    assert set(connect.APPS) == set(APPS)


@pytest.mark.parametrize("name", ["setup", *(f"setup-{app}" for app in APPS)])
def test_setup_script_is_ascii_with_windows_line_endings(name):
    raw = (ROOT / "install" / f"{name}.cmd").read_bytes()
    text = raw.decode("ascii")
    assert raw.count(b"\n") == raw.count(b"\r\n") > 0
    assert SOURCE in text
    app = name.partition("-")[2]
    assert re.findall(r"origin-pro-connect (\S+)", text) == ["folder", *filter(None, [app])]
    with zipfile.ZipFile(ROOT / "install" / f"{name}.zip") as archive:
        assert archive.namelist() == [f"{name}.cmd"]
        assert archive.read(f"{name}.cmd") == raw, "put the new script in its zip"


@pytest.mark.parametrize("name", ["README.md", "README.zh-TW.md", "docs/GUIDE.md",
                                  "docs/GUIDE.zh-TW.md"])
def test_docs_install_the_released_version(name):
    text = (ROOT / name).read_text(encoding="utf-8")
    links = re.findall(r"https://github\.com/shu-xiao/Origin-Pro-MCP/archive/\S+?\.zip", text)
    assert set(links) <= {SOURCE}
