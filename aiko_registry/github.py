"""The little of GitHub the registry needs: releases, downloads, attestations."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from . import RELEASE_WORKFLOW

API = "https://api.github.com"
MAX_DOWNLOAD = 256 * 1024 * 1024


class GitHubError(RuntimeError):
    """GitHub said no, or said something the registry cannot use."""


def _request(url: str, *, accept: str = "application/vnd.github+json") -> bytes:
    headers = {"Accept": accept, "User-Agent": "aiko-registry"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and url.startswith(API):
        headers["Authorization"] = f"Bearer {token}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
            data = r.read(MAX_DOWNLOAD + 1)
    except OSError as e:
        raise GitHubError(f"{url}: {e}") from e
    if len(data) > MAX_DOWNLOAD:
        raise GitHubError(f"{url}: larger than {MAX_DOWNLOAD} bytes")
    return data


def api(path: str) -> Any:
    return json.loads(_request(f"{API}/{path.lstrip('/')}"))


def release(repo: str, tag: str) -> dict[str, Any]:
    return api(f"repos/{repo}/releases/tags/{tag}")


def download(url: str) -> bytes:
    if not url.startswith("https://"):
        raise GitHubError(f"{url}: only https downloads")
    return _request(url, accept="application/octet-stream")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_attestation(data: bytes, *, repo: str, filename: str) -> str:
    """Check that the registry's release workflow built these bytes in `repo`.

    Runs `gh attestation verify` with the signer workflow pinned, so "some
    workflow built it" is not enough. Returns the commit the build ran on.
    """
    if shutil.which("gh") is None:
        raise GitHubError("the GitHub CLI (gh) is needed to check build attestations")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / filename
        path.write_bytes(data)
        result = subprocess.run(
            [
                "gh", "attestation", "verify", str(path),
                "--repo", repo,
                "--signer-workflow", RELEASE_WORKFLOW,
                "--format", "json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
    if result.returncode != 0:
        raise GitHubError(
            f"{filename}: no valid build attestation from {RELEASE_WORKFLOW} in {repo}: "
            f"{(result.stderr or result.stdout).strip()}"
        )
    return attested_commit(json.loads(result.stdout))


def attested_commit(results: Any) -> str:
    """The source commit named in `gh attestation verify --format json` output."""
    for item in results or []:
        statement = (
            item.get("verificationResult", {}).get("statement", {}) if isinstance(item, dict) else {}
        )
        build = statement.get("predicate", {}).get("buildDefinition", {})
        for dep in build.get("resolvedDependencies", []):
            commit = dep.get("digest", {}).get("gitCommit")
            if commit:
                return str(commit)
    raise GitHubError("the attestation names no source commit")


def graphql(query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
    """One GraphQL call with the workflow's token; the `data` part of the answer."""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise GitHubError("GraphQL needs GITHUB_TOKEN")
    body = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
    request = urllib.request.Request(
        f"{API}/graphql",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "aiko-registry",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as r:
            answer = json.loads(r.read())
    except OSError as e:
        raise GitHubError(f"GraphQL: {e}") from e
    if answer.get("errors"):
        raise GitHubError(f"GraphQL: {answer['errors']}")
    return answer["data"]
