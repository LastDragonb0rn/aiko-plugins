"""Is the vault on this computer the one whose code you read here?

    git checkout <the commit the vault's page or the store names>
    python official/vault/check.py [the installed folder, or a .aiko package]

Without an argument it looks in ~/.aiko/plugins/vault. It needs Python alone, asks Aiko
nothing and writes nothing. It ends with 0 when every file is the same, with 1 when one
is not, and with 2 when there was nothing to compare.

It tells what lies on the disk, not what a dishonest program does with it.
"""

import hashlib
import os
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKIPPED = {"__pycache__", ".git"}
#: What a package holds; the rest of this folder (this script, the cases) stays in the repository.
PACKED = {"plugin.toml", "README.md", "server"}


def in_folder(root: Path) -> dict[str, bytes]:
    """Every file under `root`, by name."""
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


def in_package(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as package:
        return {i.filename: package.read(i) for i in package.infolist() if not i.is_dir()}


def plain(data: bytes) -> bytes:
    """Git on Windows may write other line ends into your copy; nothing else is forgiven."""
    return data.replace(b"\r\n", b"\n")


def main(given: list[str]) -> int:
    home = Path(os.environ.get("AIKO_HOME") or Path.home() / ".aiko")
    target = Path(given[0]) if given else home / "plugins" / "vault"
    try:
        found = in_package(target) if target.is_file() else in_folder(target)
    except (OSError, zipfile.BadZipFile) as e:
        print(f"Cannot be read: {target} ({e})")
        return 2
    if not found:
        print(f"No vault here: {target}")
        return 2
    if target.is_file():
        print(f"SHA-256: {hashlib.sha256(target.read_bytes()).hexdigest()}")
    # Python's own copy of this file is no part of the vault.
    ours = {
        name: data
        for name, data in in_folder(HERE).items()
        if not SKIPPED & set(name.split("/")) and not name.endswith(".pyc")
    }
    lacks = sorted(ours.keys() - found.keys())
    wrong = [f"missing: {name}" for name in lacks if name.split("/")[0] in PACKED]
    wrong += [f"not in the open code: {name}" for name in sorted(found.keys() - ours.keys())]
    wrong += [
        f"changed: {name}"
        for name in sorted(ours.keys() & found.keys())
        if plain(ours[name]) != plain(found[name])
    ]
    for line in wrong:
        print(line)
    if any(name.endswith(".pyc") for name in found):
        print(
            "Python may run compiled files (.pyc) in place of the open ones; Aiko makes none there."
        )
    if wrong:
        print(f"NOT the open code: {len(wrong)} of the files above differ.")
        return 1
    print(f"All {len(found)} files are the same as the open code.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
