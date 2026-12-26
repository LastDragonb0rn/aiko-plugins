"""Turning a GitHub release into a listing, and checking listings against
the bytes they name.

`ingest` reads a release that the registry's release workflow made, checks
the package's attestation, and writes `plugins/<id>/versions/<version>.json`
(and a `plugin.json` to finish by hand, for a new plugin). `verify` does the
same checks for listings that already exist; CI runs it on every pull request.
"""

import json
import re
from datetime import UTC, datetime, timezone
from pathlib import Path
from typing import Any

from . import LANGUAGES, PACKAGE_SUFFIX, PLUGIN_SCHEMA, VERSION_SCHEMA
from .github import GitHubError, download, release, sha256, verify_attestation
from .listing import Listing, load
from .manifest import Manifest, ManifestError, manifest_of_package
from .pack import package_name
from .scan import BLOCKING, scan_package

#: A pinned Python requirement, the same rule Core applies (companion/pluginhost/pydeps.py).
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([0-9][0-9A-Za-z.+!-]*)$")


class IngestError(ValueError):
    """A release or a listing that cannot be accepted."""


def check_package(
    data: bytes, version: dict[str, Any] | None = None
) -> tuple[Manifest, list[str]]:
    """The package's manifest and scan findings, refused where the registry
    cannot list it.

    With `version`, the listing must say what the manifest and the scan say.
    """
    try:
        manifest = manifest_of_package(data)
    except ManifestError as e:
        raise IngestError(str(e)) from e
    # Core installs these as pinned wheels from PyPI, digest-checked, with no
    # install code run (Aiko roadmap 6.2.2); anything looser is refused here.
    loose = [line for line in manifest.python_dependencies if not PIN.match(line.strip())]
    if loose:
        raise IngestError(
            f"{manifest.id}: [dependencies] python must pin each package as name==version, "
            f"the whole set included; not {loose[0]!r}"
        )
    findings = scan_package(data, manifest)
    if manifest.python_dependencies:
        findings = sorted({*findings, "python-packages"})
    blocked = sorted(BLOCKING.intersection(findings))
    if blocked:
        raise IngestError(f"{manifest.id} {manifest.version}: refused, the code is {blocked[0]}")
    if version is not None:
        wanted = {
            "id": manifest.id,
            "version": manifest.version,
            "aiko_api": manifest.aiko_api,
            "kind": manifest.kind,
            "experimental": manifest.experimental,
            "device": manifest.device,
            "permissions": manifest.permissions,
            "findings": findings,
            # Named only by a plugin that has one.
            "later_gb": manifest.later_gb or None,
        }
        wrong = [k for k, v in wanted.items() if version.get(k) != v]
        if wrong:
            raise IngestError(
                f"{manifest.id} {manifest.version}: the listing differs from the package's "
                f"plugin.toml or the code scan in {', '.join(wrong)}"
            )
    return manifest, findings


def _utc(text: str) -> str:
    return (
        datetime.fromisoformat(text.replace("Z", "+00:00"))
        .astimezone(UTC)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


def ingest(root: Path, repo: str, tag: str, *, plugin_id: str | None = None) -> list[Path]:
    """Write the listing for one release. Returns the files written."""
    rel = release(repo, tag)
    if rel.get("draft") or rel.get("prerelease"):
        raise IngestError(f"{repo}@{tag} is a draft or a pre-release")
    assets = [a for a in rel.get("assets", []) if a["name"].endswith(PACKAGE_SUFFIX)]
    if plugin_id:
        assets = [a for a in assets if a["name"].startswith(f"{plugin_id}-")]
    if len(assets) != 1:
        raise IngestError(
            f"{repo}@{tag}: expected one {PACKAGE_SUFFIX} asset"
            + (f" for '{plugin_id}'" if plugin_id else "")
            + f", found {len(assets)}"
        )
    asset = assets[0]
    data = download(asset["browser_download_url"])
    manifest, findings = check_package(data)
    if asset["name"] != package_name(manifest.id, manifest.version):
        raise IngestError(
            f"{asset['name']}: must be named {package_name(manifest.id, manifest.version)}"
        )
    commit = verify_attestation(data, repo=repo, filename=asset["name"])

    folder = root / "plugins" / manifest.id
    written = []
    plugin_path = folder / "plugin.json"
    if plugin_path.exists():
        plugin = json.loads(plugin_path.read_text(encoding="utf-8"))
        if plugin.get("source", {}).get("repo") != repo:
            raise IngestError(
                f"'{manifest.id}' is listed from {plugin['source']['repo']}, not {repo}"
            )
    else:
        plugin = {
            "schema": PLUGIN_SCHEMA,
            "id": manifest.id,
            "name": {lang: manifest.name if lang == "en" else "" for lang in LANGUAGES},
            "description": {lang: "" for lang in LANGUAGES},
            "author": manifest.author,
            "license": "",
            "category": "other",
            "source": {"repo": repo},
        }
        _write(plugin_path, plugin)
        written.append(plugin_path)

    version = {
        "schema": VERSION_SCHEMA,
        "id": manifest.id,
        "version": manifest.version,
        "published_at": _utc(rel.get("published_at") or rel["created_at"]),
        "review": "unreviewed",
        "release": {"repo": repo, "tag": tag, "commit": commit},
        "artifact": {
            "url": asset["browser_download_url"],
            "sha256": sha256(data),
            "size": len(data),
        },
        "aiko_api": manifest.aiko_api,
        "kind": manifest.kind,
        "experimental": manifest.experimental,
        "device": manifest.device,
        "permissions": manifest.permissions,
        "findings": findings,
    }
    if manifest.later_gb:
        version["later_gb"] = manifest.later_gb
    version_path = folder / "versions" / f"{manifest.version}.json"
    if version_path.exists():
        old = json.loads(version_path.read_text(encoding="utf-8"))
        if old.get("artifact", {}).get("sha256") != version["artifact"]["sha256"]:
            raise IngestError(
                f"{manifest.id} {manifest.version} is already listed with other bytes; "
                "a version is never re-released, bump it"
            )
        return written
    _write(version_path, version)
    written.append(version_path)
    return written


def verify_version(listing: Listing, version: dict[str, Any], *, attest: bool = True) -> None:
    """Download what a listing names and check it is exactly that."""
    artifact = version["artifact"]
    data = download(artifact["url"])
    if len(data) != artifact["size"] or sha256(data) != artifact["sha256"]:
        raise IngestError(
            f"{listing.id} {version['version']}: the bytes at {artifact['url']} do not match "
            "the listing's sha256 and size"
        )
    check_package(data, version)
    if attest:
        commit = verify_attestation(
            data, repo=version["release"]["repo"], filename=artifact["url"].rsplit("/", 1)[1]
        )
        if commit != version["release"]["commit"]:
            raise IngestError(
                f"{listing.id} {version['version']}: built from {commit}, "
                f"listed as {version['release']['commit']}"
            )


def verify(root: Path, paths: list[str] | None = None, *, attest: bool = True) -> list[str]:
    """Check the listed versions (all, or those whose files are in `paths`)."""
    problems = []
    wanted = {Path(p).as_posix() for p in paths} if paths is not None else None
    for listing in load(root):
        for version in listing.versions:
            rel = f"plugins/{listing.id}/versions/{version['version']}.json"
            if wanted is not None and rel not in wanted:
                continue
            try:
                verify_version(listing, version, attest=attest)
            except (IngestError, GitHubError, KeyError) as e:
                problems.append(str(e))
    return problems


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
