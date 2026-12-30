"""Reading and checking the listings: `plugins/<id>/plugin.json` and
`plugins/<id>/versions/<version>.json`.

Every rule here is mechanical; what a person still has to judge is in
POLICY.md. `problems()` lists every problem at once.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.version import InvalidVersion, Version

from . import CATEGORIES, LANGUAGES, PLUGIN_SCHEMA, VERSION_SCHEMA
from .manifest import ID_PATTERN
from .pack import package_name
from .scan import FINDINGS

REPO_PATTERN = re.compile(r"^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$")
SHA_PATTERN = re.compile(r"^[0-9a-f]{64}$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")
REVIEWS = ("unreviewed", "reviewed")


@dataclass(frozen=True)
class Policy:
    reserved_ids: frozenset[str]
    licenses: frozenset[str]
    max_package_bytes: int
    official_owners: frozenset[str]
    maintainers: frozenset[str] = frozenset()

    @classmethod
    def load(cls, root: Path) -> "Policy":
        def read(name: str) -> Any:
            return json.loads((root / "policy" / name).read_text(encoding="utf-8"))

        return cls(
            reserved_ids=frozenset(read("reserved-ids.json")["ids"]),
            licenses=frozenset(read("licenses.json")["allowed"]),
            max_package_bytes=int(read("limits.json")["max_package_bytes"]),
            official_owners=frozenset(read("publishers.json")["official"]),
            maintainers=frozenset(read("publishers.json").get("maintainers", [])),
        )


@dataclass(frozen=True)
class Listing:
    plugin: dict[str, Any]
    versions: tuple[dict[str, Any], ...]  # newest first

    @property
    def id(self) -> str:
        return str(self.plugin.get("id"))


def _texts_problems(raw: Any, where: str) -> list[str]:
    if not isinstance(raw, dict):
        return [f"{where} must be an object with {', '.join(LANGUAGES)}"]
    return [
        f"{where}.{lang} is missing or empty"
        for lang in LANGUAGES
        if not isinstance(raw.get(lang), str) or not raw[lang].strip()
    ]


def _wishes_problems(raw: Any, where: str) -> list[str]:
    """The optional `wishes` field (E40): short phrases a plugin says it answers.

    Shaped like `name`/`description` but each language holds a list of strings,
    and it is optional: a plugin that names no wish is only harder to find. When
    present, every key must be a known language and every phrase a non-empty
    string.
    """
    if raw is None:
        return []
    if not isinstance(raw, dict):
        return [
            f"{where} must be an object of {', '.join(LANGUAGES)} to lists of phrases"
        ]
    out: list[str] = []
    for lang, phrases in raw.items():
        if lang not in LANGUAGES:
            out.append(f"{where}: '{lang}' is not one of {', '.join(LANGUAGES)}")
        elif not isinstance(phrases, list) or not phrases:
            out.append(f"{where}.{lang} must be a non-empty list of phrases")
        elif any(
            not isinstance(phrase, str) or not phrase.strip() for phrase in phrases
        ):
            out.append(f"{where}.{lang} has an empty phrase")
    return out


def version_key(version: str) -> Version:
    try:
        return Version(version)
    except InvalidVersion:
        return Version("0")


def load(root: Path) -> list[Listing]:
    """Every listing under `root/plugins`, sorted by id."""
    listings = []
    for folder in sorted(p for p in (root / "plugins").iterdir() if p.is_dir()):
        plugin = json.loads((folder / "plugin.json").read_text(encoding="utf-8"))
        versions = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((folder / "versions").glob("*.json"))
        ]
        versions.sort(key=lambda v: version_key(str(v.get("version"))), reverse=True)
        listings.append(Listing(plugin=plugin, versions=tuple(versions)))
    return listings


def load_revocations(root: Path) -> list[dict[str, str]]:
    data = json.loads((root / "revocations.json").read_text(encoding="utf-8"))
    return list(data.get("revoked", []))


def is_official(repo: str, policy: Policy) -> bool:
    return repo.split("/")[0] in policy.official_owners


def plugin_problems(root: Path, listing: Listing, policy: Policy) -> list[str]:
    p = listing.plugin
    folder = root / "plugins" / str(p.get("id"))
    where = f"plugins/{folder.name}/plugin.json"
    out: list[str] = []
    if p.get("schema") != PLUGIN_SCHEMA:
        out.append(f"{where}: schema must be '{PLUGIN_SCHEMA}'")
    plugin_id = str(p.get("id", ""))
    if not ID_PATTERN.match(plugin_id):
        out.append(f"{where}: id '{plugin_id}' is not a valid id")
    if not (root / "plugins" / plugin_id).is_dir():
        out.append(f"{where}: the folder must be named after the id")
    repo = str((p.get("source") or {}).get("repo", ""))
    if not REPO_PATTERN.match(repo):
        out.append(
            f"{where}: source.repo must be 'owner/name' of a public GitHub repository"
        )
    if plugin_id in policy.reserved_ids and not is_official(repo, policy):
        out.append(f"{where}: the id '{plugin_id}' is reserved")
    if p.get("license") not in policy.licenses:
        out.append(
            f"{where}: license '{p.get('license')}' is not in policy/licenses.json"
        )
    if not str(p.get("author", "")).strip():
        out.append(f"{where}: author is required")
    if p.get("category", "other") not in CATEGORIES:
        out.append(f"{where}: category must be one of {', '.join(CATEGORIES)}")
    if "multiplayer" in p and not isinstance(p["multiplayer"], bool):
        out.append(f"{where}: multiplayer must be true or false")
    out += _texts_problems(p.get("name"), f"{where}: name")
    out += _texts_problems(p.get("description"), f"{where}: description")
    out += _wishes_problems(p.get("wishes"), f"{where}: wishes")
    return out


def version_problems(
    listing: Listing, version: dict[str, Any], policy: Policy
) -> list[str]:
    plugin_id = listing.id
    v = str(version.get("version", ""))
    where = f"plugins/{plugin_id}/versions/{v}.json"
    out: list[str] = []
    if version.get("schema") != VERSION_SCHEMA:
        out.append(f"{where}: schema must be '{VERSION_SCHEMA}'")
    if version.get("id") != plugin_id:
        out.append(f"{where}: id must be '{plugin_id}'")
    try:
        Version(v)
    except InvalidVersion:
        out.append(f"{where}: '{v}' is not a version")
    try:
        SpecifierSet(str(version.get("aiko_api", "")))
        if not version.get("aiko_api"):
            raise InvalidSpecifier("")
    except InvalidSpecifier:
        out.append(f"{where}: aiko_api is not a version range")
    if version.get("kind") not in ("code", "declarative"):
        out.append(f"{where}: kind must be 'code' or 'declarative'")
    if version.get("review") not in REVIEWS:
        out.append(f"{where}: review must be one of {', '.join(REVIEWS)}")
    for flag in ("experimental", "device"):
        if not isinstance(version.get(flag), bool):
            out.append(f"{where}: {flag} must be true or false")
    if (
        type(version.get("later_gb", 1)) is not int
        or not 1 <= version.get("later_gb", 1) <= 1000
    ):
        out.append(f"{where}: later_gb must be a whole number of gigabytes")
    if not isinstance(version.get("permissions"), dict):
        out.append(f"{where}: permissions must be an object")
    findings = version.get("findings")
    if not isinstance(findings, list) or any(f not in FINDINGS for f in findings):
        out.append(f"{where}: findings must list codes from aiko_registry/scan.py")
    elif findings != sorted(set(findings)):
        out.append(f"{where}: findings must be sorted and unique")
    release = version.get("release") or {}
    repo = str((listing.plugin.get("source") or {}).get("repo", ""))
    if release.get("repo") != repo:
        out.append(f"{where}: release.repo must be the plugin's source.repo '{repo}'")
    if not COMMIT_PATTERN.match(str(release.get("commit", ""))):
        out.append(f"{where}: release.commit must be a full commit SHA")
    tag = str(release.get("tag", ""))
    if not tag:
        out.append(f"{where}: release.tag is required")
    artifact = version.get("artifact") or {}
    expected = f"https://github.com/{repo}/releases/download/{tag}/{package_name(plugin_id, v)}"
    if artifact.get("url") != expected:
        out.append(f"{where}: artifact.url must be {expected}")
    if not SHA_PATTERN.match(str(artifact.get("sha256", ""))):
        out.append(f"{where}: artifact.sha256 must be a lowercase SHA-256")
    size = artifact.get("size")
    if not isinstance(size, int) or size <= 0:
        out.append(f"{where}: artifact.size must be a positive number of bytes")
    elif size > policy.max_package_bytes:
        out.append(
            f"{where}: the package is larger than {policy.max_package_bytes} bytes"
        )
    if not str(version.get("published_at", "")).endswith("Z"):
        out.append(
            f"{where}: published_at must be a UTC time like 2026-12-12T20:00:00Z"
        )
    return out


def problems(root: Path) -> list[str]:
    """Every problem in the listings, revocations and policy, all at once."""
    policy = Policy.load(root)
    out: list[str] = []
    listings = load(root)
    known = set()
    for listing in listings:
        out += plugin_problems(root, listing, policy)
        seen = set()
        for version in listing.versions:
            out += version_problems(listing, version, policy)
            v = str(version.get("version"))
            if v in seen:
                out.append(f"plugins/{listing.id}: version {v} is listed twice")
            seen.add(v)
            known.add((listing.id, v))
    for entry in load_revocations(root):
        if not str(entry.get("reason", "")).strip():
            out.append(
                f"revocations.json: {entry.get('id')} {entry.get('version')} needs a reason"
            )
        if (entry.get("id"), entry.get("version")) not in known:
            out.append(
                f"revocations.json: {entry.get('id')} {entry.get('version')} is not a listed version"
            )
    return out
