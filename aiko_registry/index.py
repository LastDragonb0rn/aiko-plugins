"""The index Core reads, generated from the listings and nothing else.

Deterministic: the same listings, revocations and serial give the same bytes.
No clock is read; `serial` comes from the caller (the publish workflow uses
the commit count of the listings, which only grows).
"""

from pathlib import Path
from typing import Any

from . import INDEX_SCHEMA
from .listing import Policy, is_official, load, load_revocations


def _release(version: dict[str, Any]) -> dict[str, Any]:
    artifact = version["artifact"]
    return {
        "version": version["version"],
        "aiko_api": version["aiko_api"],
        "kind": version["kind"],
        "experimental": version["experimental"],
        "device": version["device"],
        "permissions": version["permissions"],
        "findings": version["findings"],
        "review": version["review"],
        "published_at": version["published_at"],
        "url": artifact["url"],
        "sha256": artifact["sha256"],
        "size": artifact["size"],
        "commit": version["release"]["commit"],
        # What it offers to download after the install: said before it (SDK 1.29).
        **({"later_gb": version["later_gb"]} if version.get("later_gb") else {}),
    }


def _choosable(releases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The releases a Core may pick: the newest one for each `aiko_api` range.

    A Core offers the newest release whose range holds its SDK, so one behind a
    newer release of the same range is never read. Leaving those out keeps the
    index from growing with every update. `releases` is newest first.
    """
    newest: dict[str, dict[str, Any]] = {}
    for release in releases:
        newest.setdefault(release["aiko_api"], release)
    return list(newest.values())


def build(root: Path, *, serial: int) -> dict[str, Any]:
    """The `signed` part of the index."""
    policy = Policy.load(root)
    revoked = sorted(
        (
            {"id": r["id"], "version": r["version"], "reason": r["reason"]}
            for r in load_revocations(root)
        ),
        key=lambda r: (r["id"], r["version"]),
    )
    gone = {(r["id"], r["version"]) for r in revoked}
    plugins = []
    for listing in load(root):
        releases = [
            _release(v)
            for v in listing.versions
            if (listing.id, v["version"]) not in gone
        ]
        if not releases:
            continue
        p = listing.plugin
        repo = p["source"]["repo"]
        plugins.append(
            {
                "id": listing.id,
                "name": p["name"],
                "description": p["description"],
                "author": p["author"],
                "license": p["license"],
                "source": repo,
                "homepage": p.get("homepage") or f"https://github.com/{repo}",
                "tier": "official" if is_official(repo, policy) else "community",
                "category": p.get("category") or "other",
                "releases": _choosable(releases),
            }
        )
        if p.get("multiplayer") is True:
            # Friends join from their own Aiko app, with their companions.
            plugins[-1]["multiplayer"] = True
        if p.get("wishes"):
            # The wishes it answers (E40), so she can find it when none fits.
            plugins[-1]["wishes"] = p["wishes"]
    return {
        "schema": INDEX_SCHEMA,
        "serial": serial,
        "plugins": plugins,
        "revoked": revoked,
    }
