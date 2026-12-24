"""Set the version everywhere it is written, and rebuild the install files.

    python install/set_version.py 0.4.0

The install buttons, commands and files download the tag of that version, so
run this on dev before merging a release into main. Merging it makes the tag.
"""
import base64
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ("README.md", "README.zh-TW.md", "docs/GUIDE.md", "docs/GUIDE.zh-TW.md",
         "src/origin_pro_mcp/connect.py", "install/mcpb/manifest.json",
         "install/mcpb/pyproject.toml", "install/setup.cmd",
         "install/setup-codex.cmd", "install/setup-antigravity.cmd")


def with_version(text: str, version: str) -> str:
    # "/" is percent-encoded once or twice inside the install links.
    text = re.sub(r"(archive(/|%2F|%252F)refs(?:/|%2F|%252F))"
                  r"(?:heads|tags)(?:/|%2F|%252F)[\w.-]+?\.zip",
                  rf"\1tags\2v{version}.zip", text)

    def config(match):
        inner = base64.b64decode(match[1]).decode()
        return "config=" + base64.b64encode(with_version(inner, version).encode()).decode()

    return re.sub(r"config=([A-Za-z0-9+/]{40,}=*)", config, text)


def pack(target: Path, files: dict) -> None:
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in sorted(files.items()):
            # A fixed date keeps the file the same when nothing changed.
            archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)),
                             path.read_bytes(), zipfile.ZIP_DEFLATED)


def main() -> None:
    if len(sys.argv) != 2 or not re.fullmatch(r"\d+\.\d+\.\d+", sys.argv[1]):
        sys.exit(__doc__)
    version = sys.argv[1]
    for name in FILES:
        path = ROOT / name
        path.write_bytes(with_version(path.read_bytes().decode(), version).encode())
    for name, pattern in (("pyproject.toml", r'(?m)^(version = ")[^"]+'),
                          ("install/mcpb/pyproject.toml", r'(?m)^(version = ")[^"]+'),
                          ("install/mcpb/manifest.json", r'(?m)^(  "version": ")[^"]+')):
        path = ROOT / name
        text, count = re.subn(pattern, rf"\g<1>{version}", path.read_bytes().decode())
        assert count == 1, name
        path.write_bytes(text.encode())
    install = ROOT / "install"
    for script in install.glob("setup*.cmd"):
        pack(script.with_suffix(".zip"), {script.name: script})
    bundle = install / "mcpb"
    pack(install / "origin-pro.mcpb",
         {p.relative_to(bundle).as_posix(): p for p in bundle.rglob("*") if p.is_file()})


if __name__ == "__main__":
    main()
