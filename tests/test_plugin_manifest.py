"""The repository doubles as a Claude plugin and its marketplace."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_marketplace_lists_this_repo_as_the_plugin():
    (entry,) = _load(".claude-plugin/marketplace.json")["plugins"]
    assert entry["source"] == "./"
    assert entry["name"] == _load(".claude-plugin/plugin.json")["name"]


def test_plugin_runs_the_bundled_source():
    server = _load(".mcp.json")["mcpServers"]["origin-pro"]
    assert server["command"] == "uvx"
    assert server["args"][-3:] == ["--from", "${CLAUDE_PLUGIN_ROOT}", "origin-pro-mcp"]
    assert server["env"]["ORIGIN_PRO_MCP_REQUIRE_WINDOWS"] == "1"


def test_no_top_level_bin():
    # claude.ai and Cowork refuse a plugin that has one.
    assert not (ROOT / "bin").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="checks the non-Windows exit")
def test_require_windows_exits_off_windows():
    env = {**os.environ, "ORIGIN_PRO_MCP_REQUIRE_WINDOWS": "1",
           "PYTHONPATH": str(ROOT / "src")}
    proc = subprocess.run([sys.executable, "-m", "origin_pro_mcp"], env=env,
                          stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode != 0
    assert "only on Windows" in proc.stderr
    assert proc.stdout == ""
