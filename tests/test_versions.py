"""Official plugins move by small version steps (README, «Versions»).

NZ 2026-12-24: «Не надо там сильно их бампать». A change to an official
plugin raises the patch number (2.1.4 -> 2.1.5); a new feature people will
notice may raise the minor one (2.1.4 -> 2.2.0); the major number is never
raised without the owner. Versions are plain X.Y.Z: Core's store offers the
highest listed release to everyone, so a pre-release («2.1.5rc1») would reach
every user, not only the test Core.

Checked: each official plugin's `plugin.toml` version against the highest
version already listed in `plugins/<id>/versions/`.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version

ROOT = Path(__file__).resolve().parents[1]
OFFICIAL = ROOT / "official"
PLAIN = re.compile(r"^\d+\.\d+\.\d+$")


def official() -> list[tuple[str, str]]:
    found = []
    for toml in sorted(OFFICIAL.glob("*/plugin.toml")):
        data = tomllib.loads(toml.read_text(encoding="utf-8"))
        data = data.get("plugin", data)
        found.append((str(data["id"]), str(data["version"])))
    return found


def listed(plugin_id: str) -> list[Version]:
    folder = ROOT / "plugins" / plugin_id / "versions"
    return sorted(Version(p.stem) for p in folder.glob("*.json"))


def small_step(old: Version, new: Version) -> bool:
    if new == old:
        return True
    a, b = old.release[:3], new.release[:3]
    if b[0] != a[0]:
        return False
    if b[1] == a[1]:
        return b[2] == a[2] + 1
    return b[1] == a[1] + 1 and b[2] == 0


@pytest.mark.parametrize(("plugin_id", "version"), official())
def test_an_official_version_is_plain(plugin_id: str, version: str):
    assert PLAIN.match(version), f"{plugin_id} {version}: use plain X.Y.Z"


@pytest.mark.parametrize(("plugin_id", "version"), official())
def test_an_official_version_moves_one_small_step(plugin_id: str, version: str):
    released = listed(plugin_id)
    if not released:
        return
    last = released[-1]
    assert small_step(last, Version(version)), (
        f"{plugin_id}: {last} -> {version}; raise the patch number "
        "(or the minor one for a new feature), never the major one"
    )


@pytest.mark.parametrize(
    ("old", "new", "ok"),
    [
        ("2.1.4", "2.1.5", True),
        ("2.1.4", "2.2.0", True),
        ("2.1.4", "2.1.4", True),
        ("2.1.4", "2.1.6", False),
        ("2.1.4", "2.2.1", False),
        ("2.1.4", "3.0.0", False),
    ],
)
def test_what_counts_as_a_small_step(old: str, new: str, ok: bool):
    assert small_step(Version(old), Version(new)) is ok
