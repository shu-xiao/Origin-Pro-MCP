"""Add this server to an AI app that has no install button.

    origin-pro-connect codex         ChatGPT desktop, Codex app, CLI and IDE
    origin-pro-connect antigravity   Google Antigravity

Only the ``origin-pro`` entry is added. Other settings are kept, an existing
``origin-pro`` entry is left alone, and the previous file is copied to
``<file>.before-origin-pro``. A file that cannot be read is not touched.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    tomllib = None

NAME = "origin-pro"
SOURCE = "https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/heads/main.zip"
COMMAND = "uvx"
ARGS = ["--quiet", "--from", SOURCE, "origin-pro-mcp"]

# Codex waits 10 s for a server to start and 60 s for a tool by default, which
# is too short for a cold Origin start.
CODEX_ENTRY = f"""[mcp_servers.{NAME}]
command = {json.dumps(COMMAND)}
args = {json.dumps(ARGS)}
startup_timeout_sec = 120
tool_timeout_sec = 300
"""


class ConnectError(Exception):
    """The settings file was left unchanged; the message says why."""


def codex_path() -> Path:
    home = os.environ.get("CODEX_HOME")
    return (Path(home) if home else Path.home() / ".codex") / "config.toml"


def antigravity_path() -> Path:
    return Path.home() / ".gemini" / "config" / "mcp_config.json"


def _parse_toml(text: str, path: Path) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConnectError(f"{path} is not valid TOML ({exc}).") from exc


def codex_text(text: str, path: Path) -> str | None:
    """``text`` with the entry added, or None when it is already there."""
    if re.search(r"^\s*\[\s*mcp_servers\s*\.\s*[\"']?origin-pro[\"']?\s*[\].]",
                 text, re.MULTILINE):
        return None
    if tomllib and NAME in _parse_toml(text, path).get("mcp_servers", {}):
        return None
    new = (text.rstrip() + "\n\n" if text.strip() else "") + CODEX_ENTRY
    if tomllib:
        _parse_toml(new, path)
    return new


def antigravity_text(text: str, path: Path) -> str | None:
    """``text`` with the entry added, or None when it is already there."""
    try:
        config = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError as exc:
        raise ConnectError(f"{path} is not valid JSON ({exc}).") from exc
    servers = config.setdefault("mcpServers", {}) if isinstance(config, dict) else None
    if not isinstance(servers, dict):
        raise ConnectError(f"{path} does not have the expected mcpServers section.")
    if NAME in servers:
        return None
    servers[NAME] = {"command": COMMAND, "args": ARGS}
    return json.dumps(config, indent=2, ensure_ascii=False) + "\n"


APPS = {"codex": (codex_path, codex_text),
        "antigravity": (antigravity_path, antigravity_text)}


def connect(app: str) -> str:
    """Add the entry to ``app``'s settings file and say what happened."""
    find, edit = APPS[app]
    path = find()
    if path.is_symlink():
        path = path.resolve()
    try:
        old = path.read_text(encoding="utf-8-sig") if path.exists() else ""
        new = edit(old, path)
        if new is None:
            return f"origin-pro is already in {path}. Nothing was changed."
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            shutil.copy2(path, path.with_name(path.name + ".before-origin-pro"))
        temp = path.with_name(path.name + ".origin-pro-tmp")
        temp.write_text(new, encoding="utf-8")
        os.replace(temp, path)
    except (OSError, UnicodeDecodeError) as exc:
        raise ConnectError(f"Could not update {path}: {exc}") from exc
    return f"Added origin-pro to {path}."


def main(argv: list | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0] not in APPS:
        print("Usage: origin-pro-connect " + "|".join(APPS), file=sys.stderr)
        return 2
    try:
        print(connect(args[0]))
    except ConnectError as exc:
        print(f"{exc} Nothing was changed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
