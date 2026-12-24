"""Add this server to an AI app that has no install button.

    origin-pro-connect codex         ChatGPT desktop, Codex app, CLI and IDE
    origin-pro-connect antigravity   Google Antigravity
    origin-pro-connect folder        ask which folder the server may write to

Only the ``origin-pro`` entry is added. Other settings are kept, an existing
``origin-pro`` entry only gets this version's download address, and the
previous file is copied to
``<file>.before-origin-pro``. A file that cannot be read is not touched.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from pathlib import Path

from .labtalk_safe import ALLOWED_ROOTS_ENV
from .settings import settings_path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    tomllib = None

NAME = "origin-pro"
SOURCE = "https://github.com/shu-xiao/Origin-Pro-MCP/archive/refs/tags/v0.4.0.zip"
COMMAND = "uvx"
ARGS = ["--quiet", "--from", SOURCE, "origin-pro-mcp"]
_ANY_SOURCE = re.compile(
    r"https://github\.com/shu-xiao/Origin-Pro-MCP/archive/refs/[^\s\"']+?\.zip")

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


def _updated(text: str) -> str | None:
    """``text`` pointing at this version, or None when it already does."""
    new = _ANY_SOURCE.sub(SOURCE, text)
    return None if new == text else new


def _parse_toml(text: str, path: Path) -> dict:
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConnectError(f"{path} is not valid TOML ({exc}).") from exc


def codex_text(text: str, path: Path) -> str | None:
    """``text`` with the entry added, or None when nothing changes."""
    if re.search(r"^\s*\[\s*mcp_servers\s*\.\s*[\"']?origin-pro[\"']?\s*[\].]",
                 text, re.MULTILINE):
        return _updated(text)
    if tomllib and NAME in _parse_toml(text, path).get("mcp_servers", {}):
        return _updated(text)
    new = (text.rstrip() + "\n\n" if text.strip() else "") + CODEX_ENTRY
    if tomllib:
        _parse_toml(new, path)
    return new


def antigravity_text(text: str, path: Path) -> str | None:
    """``text`` with the entry added, or None when nothing changes."""
    try:
        config = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError as exc:
        raise ConnectError(f"{path} is not valid JSON ({exc}).") from exc
    servers = config.setdefault("mcpServers", {}) if isinstance(config, dict) else None
    if not isinstance(servers, dict):
        raise ConnectError(f"{path} does not have the expected mcpServers section.")
    if NAME in servers:
        return _updated(text)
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
        _replace_file(path, new)
    except (OSError, UnicodeDecodeError) as exc:
        raise ConnectError(f"Could not update {path}: {exc}") from exc
    return f"origin-pro is now set up in {path}."


def _replace_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copy2(path, path.with_name(path.name + ".before-origin-pro"))
    temp = path.with_name(path.name + ".origin-pro-tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def _documents() -> Path:
    try:  # the real place, also when OneDrive has moved it
        from win32com.shell import shell, shellcon

        return Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PERSONAL, None, 0))
    except Exception:  # noqa: BLE001 - off Windows, or the shell refused
        return Path.home() / "Documents"


def choose_folder(ask=input) -> str:
    """Ask for the folder the server may write to and save it in settings.json.
    A choice made earlier is kept."""
    path = Path(settings_path())
    try:
        text = path.read_text(encoding="utf-8-sig") if path.exists() else "{}"
        data = json.loads(text)
    except (OSError, ValueError) as exc:
        raise ConnectError(f"Cannot read {path} ({exc}).") from exc
    if not isinstance(data, dict):
        raise ConnectError(f"{path} must hold one JSON object.")
    if ALLOWED_ROOTS_ENV in data:
        return f"Origin files can be saved in: {data[ALLOWED_ROOTS_ENV] or 'any folder'}"
    default = _documents() / "Origin MCP"
    print("Which folder may the AI save Origin projects and graphs in?\n"
          "Include the folder of your existing projects if the AI should save those.\n"
          f"Press Enter to use {default}")
    while True:
        try:
            answer = ask("Folder: ").strip().strip('"').strip()
        except EOFError:
            answer = ""
        folder = Path(answer) if answer else default
        if not folder.is_absolute() or ";" in str(folder):
            print("Type a full path without ';', such as C:\\Data\\Origin.")
            continue
        try:
            folder.mkdir(parents=True, exist_ok=True)
            break
        except OSError as exc:
            if not answer:
                raise ConnectError(f"Cannot create {folder} ({exc}).") from exc
            print(f"Cannot use {folder}: {exc}")
    data[ALLOWED_ROOTS_ENV] = str(folder)
    try:
        _replace_file(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    except OSError as exc:
        raise ConnectError(f"Could not update {path}: {exc}") from exc
    return f"Origin files can be saved in: {folder}\nTo change this, edit {path}"


def main(argv: list | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1 or args[0] not in (*APPS, "folder"):
        print("Usage: origin-pro-connect " + "|".join((*APPS, "folder")), file=sys.stderr)
        return 2
    try:
        print(choose_folder() if args[0] == "folder" else connect(args[0]))
    except ConnectError as exc:
        print(f"{exc} Nothing was changed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
