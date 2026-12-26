"""The list in parts, for a store of thousands (`v2/`, beside the one file of `v1/`).

    v2/root.json                 signed: serial, revocations, the parts' hashes
    v2/parts/<sha256>.json       up to `PART_LIMIT` bytes of plugins each

The signature on the root covers every part through its hash, so Core checks
one small signature and downloads only the parts it does not have. A part is
named by its content: a web cache can never pair a new root with an old part.

A plugin's place comes from the hash of its id. A part that outgrows the limit
splits in two and the others stay as they are, so an update changes one part.
"""

import hashlib
from pathlib import Path
from typing import Any

from . import PART_SCHEMA, ROOT_SCHEMA
from .canonical import canonical
from .sign import SignatureError

# Reading one JSON text holds Python's lock to its end, on any thread, and
# Core's voice waits for it: half a megabyte takes a few milliseconds.
PART_LIMIT = 512 * 1024


def _part(plugins: list[dict[str, Any]]) -> bytes:
    return canonical({"schema": PART_SCHEMA, "plugins": plugins})


def split(plugins: list[dict[str, Any]], *, limit: int = PART_LIMIT) -> list[bytes]:
    """The plugins as parts, each within `limit` (a plugin larger than it stands alone)."""

    def place(plugin: dict[str, Any]) -> int:
        return int.from_bytes(hashlib.sha256(plugin["id"].encode("utf-8")).digest(), "big")

    def cut(group: list[tuple[int, dict[str, Any]]], bit: int) -> list[bytes]:
        if not group:
            return []
        part = _part([plugin for _, plugin in group])
        if len(part) <= limit or len(group) == 1:
            return [part]
        halves: tuple[list, list] = ([], [])
        for item in group:
            halves[item[0] >> bit & 1].append(item)
        return cut(halves[0], bit - 1) + cut(halves[1], bit - 1)

    return cut(sorted(((place(p), p) for p in plugins), key=lambda item: item[0]), 255)


def write_parts(index: dict[str, Any], folder: Path, *, limit: int = PART_LIMIT) -> dict[str, Any]:
    """Writes the parts of an index (`index.build`); returns the root's `signed` part."""
    parts = []
    (folder / "parts").mkdir(parents=True, exist_ok=True)
    for data in split(index["plugins"], limit=limit):
        sha256 = hashlib.sha256(data).hexdigest()
        (folder / "parts" / f"{sha256}.json").write_bytes(data)
        parts.append({"sha256": sha256, "size": len(data)})
    return {
        "schema": ROOT_SCHEMA,
        "serial": index["serial"],
        "count": len(index["plugins"]),
        "parts": parts,
        "revoked": index["revoked"],
    }


def check_parts(root: dict[str, Any], folder: Path) -> None:
    """Every part the root names lies beside it with the same bytes."""
    for part in root["parts"]:
        path = folder / "parts" / f"{part['sha256']}.json"
        if not path.is_file():
            raise SignatureError(f"part {part['sha256']} is missing")
        data = path.read_bytes()
        if len(data) != part["size"] or hashlib.sha256(data).hexdigest() != part["sha256"]:
            raise SignatureError(f"part {part['sha256']} has other bytes than the root says")
