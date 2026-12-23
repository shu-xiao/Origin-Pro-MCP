"""The README's install buttons and files all start the same server."""
import base64
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import pytest

ROOT = Path(__file__).resolve().parent.parent
SOURCE = "https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip"
ARGS = ["--quiet", "--from", SOURCE, "origin-pro-mcp"]


def _query(link):
    return {k: v[0] for k, v in parse_qs(urlsplit(link).query).items()}


@pytest.mark.parametrize("readme", ["README.md", "README.zh-TW.md"])
def test_install_buttons(readme):
    text = (ROOT / readme).read_text(encoding="utf-8")
    links = {urlsplit(u).netloc: _query(u)
             for u in re.findall(r"\]\((https://[^)\s]+\?[^)\s]+)\)", text)}
    links.pop("img.shields.io", None)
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
    assert "uvx " + " ".join(ARGS) in text


def test_claude_desktop_bundle_matches_its_source():
    folder = ROOT / "install" / "mcpb"
    with zipfile.ZipFile(ROOT / "install" / "origin-pro.mcpb") as bundle:
        packed = {n: bundle.read(n).decode("utf-8").replace("\r\n", "\n")
                  for n in bundle.namelist() if not n.endswith("/")}
    source = {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8")
              for p in folder.rglob("*") if p.is_file()}
    assert packed == source, "rebuild it: npx @anthropic-ai/mcpb pack install/mcpb install/origin-pro.mcpb"
    server = json.loads(source["manifest.json"])["server"]
    assert server["mcp_config"] == {"command": "uv", "args": ["tool", "run", *ARGS]}
    assert SOURCE in source["pyproject.toml"]


def test_setup_script_is_ascii_with_windows_line_endings():
    raw = (ROOT / "install" / "setup.cmd").read_bytes()
    raw.decode("ascii")
    assert raw.count(b"\n") == raw.count(b"\r\n") > 0
    assert SOURCE.encode() in raw
    with zipfile.ZipFile(ROOT / "install" / "setup.zip") as archive:
        assert archive.namelist() == ["setup.cmd"]
        assert archive.read("setup.cmd") == raw, "put the new setup.cmd in setup.zip"
