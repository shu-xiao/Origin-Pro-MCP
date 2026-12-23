"""Per-computer settings file: ``%USERPROFILE%\\.origin-pro-mcp\\settings.json``.

The Claude plugin is the same on every computer, so a setting that names local
folders (``ORIGIN_PRO_MCP_ALLOWED_ROOTS``) cannot live in its ``.mcp.json``.
Windows user variables are no substitute: MCP clients may start servers with a
reduced environment, and the write sandbox would then be off without a word.
"""
from __future__ import annotations

import json
import os
import sys

PREFIX = "ORIGIN_PRO_MCP_"


def settings_path() -> str:
    # The user profile, not %LOCALAPPDATA%: see daemon.default_lockfile_path.
    base = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    return os.path.join(base, ".origin-pro-mcp", "settings.json")


def load_settings() -> None:
    """Fill unset ``ORIGIN_PRO_MCP_*`` variables from the settings file.

    A real environment variable wins. No file means no change. A file that
    cannot be used stops the program: carrying on could run without the write
    limits it was meant to set.
    """
    path = settings_path()
    try:
        # utf-8-sig: Notepad and PowerShell may write a byte order mark.
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return
    except (OSError, ValueError) as exc:
        sys.exit(f"origin-pro-mcp: cannot read {path}: {exc}")
    if not isinstance(data, dict):
        sys.exit(f"origin-pro-mcp: {path} must hold one JSON object.")
    for name, value in data.items():
        if not name.startswith(PREFIX) or not isinstance(value, str):
            sys.exit(f"origin-pro-mcp: {path}: {name!r} must be an "
                     f"{PREFIX}* name with a text value in quotes.")
    for name, value in data.items():
        os.environ.setdefault(name, value)
