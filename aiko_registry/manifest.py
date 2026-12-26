"""The parts of a plugin's `plugin.toml` the registry needs.

Core checks the whole manifest when it installs a package; the registry reads
only what goes into a listing and refuses what it cannot list.
"""

import io
import re
import tomllib
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

MANIFEST_NAME = "plugin.toml"
ID_PATTERN = re.compile(r"^[a-z][a-z0-9-]{1,63}$")


class ManifestError(ValueError):
    """A manifest the registry cannot list."""


@dataclass(frozen=True)
class Manifest:
    id: str
    version: str
    name: str
    author: str
    aiko_api: str
    kind: str
    experimental: bool
    device: bool
    permissions: dict[str, list[str]] = field(default_factory=dict)
    python_dependencies: tuple[str, ...] = ()
    # Gigabytes the plugin offers to download after the install (SDK 1.29).
    later_gb: int = 0


def parse(text: str) -> Manifest:
    try:
        data: dict[str, Any] = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise ManifestError(f"{MANIFEST_NAME} is not valid TOML ({e})") from e
    plugin = data.get("plugin", {})
    entry = data.get("entry", {})
    problems = []
    plugin_id = str(plugin.get("id", ""))
    if not ID_PATTERN.match(plugin_id):
        problems.append(f"plugin.id '{plugin_id}' is not a valid id")
    version = str(plugin.get("version", ""))
    try:
        Version(version)
    except InvalidVersion:
        problems.append(f"plugin.version '{version}' is not a version")
    api = str(plugin.get("aiko_api", ""))
    try:
        if not api:
            raise InvalidSpecifier(api)
        SpecifierSet(api)
    except InvalidSpecifier:
        problems.append(f"plugin.aiko_api '{api}' is not a version range")
    kind = str(plugin.get("kind", "code"))
    if kind not in ("code", "declarative"):
        problems.append(f"plugin.kind '{kind}' is not 'code' or 'declarative'")
    later_gb = data.get("data", {}).get("later_gb", 0)
    if type(later_gb) is not int or not 0 <= later_gb <= 1000:
        problems.append("data.later_gb must be a whole number of gigabytes")
    if problems:
        raise ManifestError("; ".join(problems))
    return Manifest(
        id=plugin_id,
        version=version,
        name=str(plugin.get("name", "")),
        author=str(plugin.get("author", "")),
        aiko_api=api,
        kind=kind,
        experimental=plugin.get("experimental") is True,
        device=bool(entry.get("device")),
        permissions={k: [str(x) for x in v] for k, v in data.get("permissions", {}).items()},
        python_dependencies=tuple(data.get("dependencies", {}).get("python", [])),
        later_gb=later_gb,
    )


def read_manifest(root: Path) -> Manifest:
    path = root / MANIFEST_NAME
    if not path.is_file():
        raise ManifestError(f"{root}: no {MANIFEST_NAME}")
    return parse(path.read_text(encoding="utf-8"))


def manifest_of_package(data: bytes) -> Manifest:
    """The manifest inside a `.aiko` package."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            text = archive.read(MANIFEST_NAME).decode("utf-8")
    except (zipfile.BadZipFile, KeyError) as e:
        raise ManifestError(f"not a package with a {MANIFEST_NAME} at its root") from e
    return parse(text)
