"""Building a `.aiko` package, byte for byte the way Core builds one.

A package is a zip of the plugin directory with fixed dates and file modes, so
the same files always make the same bytes. Only what Core runs or shows goes
in: page sources, tests and build tools stay out.
"""

import io
import zipfile
from pathlib import Path

from .manifest import MANIFEST_NAME, read_manifest

# Top-level entries of a plugin directory that go into its package.
INCLUDED = {MANIFEST_NAME, "game.md", "server", "device", "client", "assets", "locales", "README.md"}
INCLUDED_PREFIXES = ("LICENSE", "icon.")

_SKIPPED_DIRS = {"__pycache__", ".git", "node_modules", ".venv"}


class PackError(ValueError):
    """A plugin directory that cannot be packed."""


def collect(root: Path) -> dict[str, bytes]:
    """The files of a package, by their path inside it."""
    files: dict[str, bytes] = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root)
        top = relative.parts[0]
        if top not in INCLUDED and not top.startswith(INCLUDED_PREFIXES):
            continue
        if any(part in _SKIPPED_DIRS for part in relative.parts) or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise PackError(f"{relative}: symbolic links cannot go into a package")
        if path.is_file():
            files[relative.as_posix()] = path.read_bytes()
    return files


def pack(root: Path) -> bytes:
    """The unsigned, reproducible package of the plugin in `root`."""
    read_manifest(root)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(collect(root).items()):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o644 << 16
            # Pinned, or a package built on Windows hashes differently.
            entry.create_system = 3
            archive.writestr(entry, data)
    return buffer.getvalue()


def package_name(plugin_id: str, version: str) -> str:
    return f"{plugin_id}-{version}.aiko"
