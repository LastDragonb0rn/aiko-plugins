import json

import pytest
from conftest import plugin_file, write

from aiko_registry import ingest as ingest_module
from aiko_registry.github import attested_commit
from aiko_registry.ingest import IngestError, check_package, ingest, verify
from aiko_registry.listing import problems
from aiko_registry.pack import pack

COMMIT = "c" * 40


def _plugin(tmp_path, version="1.0.0", extra=""):
    root = tmp_path / "src"
    (root / "server" / "dice_pro").mkdir(parents=True)
    (root / "plugin.toml").write_text(
        f'[plugin]\nid = "dice-pro"\nname = "Dice Pro"\nversion = "{version}"\n'
        f'author = "Someone"\naiko_api = ">=1.0,<2.0"\n[entry]\nserver = "dice_pro:register"\n{extra}'
    )
    (root / "server" / "dice_pro" / "__init__.py").write_text("def register(ctx): pass\n")
    return pack(root)


@pytest.fixture
def github(monkeypatch):
    """A fake GitHub: one release per tag, with its asset bytes."""
    releases: dict[str, tuple[dict, bytes]] = {}

    def release(repo, tag):
        return releases[tag][0]

    def download(url):
        for meta, data in releases.values():
            if meta["assets"][0]["browser_download_url"] == url:
                return data
        raise AssertionError(url)

    monkeypatch.setattr(ingest_module, "release", release)
    monkeypatch.setattr(ingest_module, "download", download)
    monkeypatch.setattr(ingest_module, "verify_attestation", lambda data, repo, filename: COMMIT)

    def add(tag, data, name):
        releases[tag] = (
            {
                "published_at": "2026-12-12T21:00:00+02:00",
                "assets": [
                    {
                        "name": name,
                        "browser_download_url": f"https://github.com/someone/aiko-dice/releases/download/{tag}/{name}",
                    }
                ],
            },
            data,
        )

    return add


def test_ingest_writes_a_listing_that_verifies(registry, tmp_path, github):
    data = _plugin(tmp_path)
    github("v1.0.0", data, "dice-pro-1.0.0.aiko")
    written = ingest(registry, "someone/aiko-dice", "v1.0.0")
    assert len(written) == 2
    version = json.loads((registry / "plugins/dice-pro/versions/1.0.0.json").read_text())
    assert version["release"]["commit"] == COMMIT
    assert version["published_at"] == "2026-12-12T19:00:00Z"
    assert version["review"] == "unreviewed"
    # The new plugin.json still needs its texts and licence from a person.
    assert any("description.en" in p for p in problems(registry))
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    assert problems(registry) == []
    assert verify(registry) == []


def test_a_version_is_never_re_released_with_other_bytes(registry, tmp_path, github):
    github("v1.0.0", _plugin(tmp_path), "dice-pro-1.0.0.aiko")
    ingest(registry, "someone/aiko-dice", "v1.0.0")
    github("v1.0.0", _plugin(tmp_path / "b", extra="# changed\n"), "dice-pro-1.0.0.aiko")
    with pytest.raises(IngestError, match="never re-released"):
        ingest(registry, "someone/aiko-dice", "v1.0.0")


def test_wrong_asset_name_and_loose_python_dependencies_are_refused(registry, tmp_path, github):
    github("v1.0.0", _plugin(tmp_path), "dice.aiko")
    with pytest.raises(IngestError, match="must be named"):
        ingest(registry, "someone/aiko-dice", "v1.0.0")
    for loose in ["requests", "requests>=2", "pkg @ https://x/y.whl"]:
        with pytest.raises(IngestError, match="name==version"):
            check_package(_plugin(tmp_path / loose.replace("/", "_"), extra=f'[dependencies]\npython = ["{loose}"]\n'))


def test_pinned_python_dependencies_are_listed_with_a_finding(tmp_path):
    manifest, findings = check_package(
        _plugin(tmp_path, extra='[dependencies]\npython = ["humanize==4.11.0"]\n')
    )
    assert manifest.python_dependencies == ("humanize==4.11.0",)
    assert "python-packages" in findings


def test_swapped_bytes_fail_verification(registry, tmp_path, github):
    github("v1.0.0", _plugin(tmp_path), "dice-pro-1.0.0.aiko")
    ingest(registry, "someone/aiko-dice", "v1.0.0")
    github("v1.0.0", _plugin(tmp_path / "b", extra="# evil\n"), "dice-pro-1.0.0.aiko")
    assert any("do not match" in p for p in verify(registry))


def test_listing_must_match_the_manifest(tmp_path):
    data = _plugin(tmp_path, extra='[permissions]\nscreen = ["look"]\n')
    with pytest.raises(IngestError, match="permissions"):
        check_package(
            data,
            {"id": "dice-pro", "version": "1.0.0", "aiko_api": ">=1.0,<2.0", "kind": "code",
             "experimental": False, "device": False, "permissions": {}, "findings": []},
        )


def test_attested_commit_is_read_from_gh_output():
    out = [{"verificationResult": {"statement": {"predicate": {"buildDefinition": {
        "resolvedDependencies": [{"uri": "git+https://github.com/o/r@refs/tags/v1",
                                  "digest": {"gitCommit": COMMIT}}]}}}}}]
    assert attested_commit(out) == COMMIT


def test_a_later_download_is_named_in_the_listing_and_the_index(registry, tmp_path, github):
    """Aiko SDK 1.29: the store says before the install how much is offered after it."""
    from aiko_registry.index import build

    github("v1.0.0", _plugin(tmp_path, extra="[data]\nlater_gb = 8\n"), "dice-pro-1.0.0.aiko")
    ingest(registry, "someone/aiko-dice", "v1.0.0")
    path = registry / "plugins" / "dice-pro" / "versions" / "1.0.0.json"
    listed = json.loads(path.read_text())
    assert listed["later_gb"] == 8 and verify(registry) == []
    (plugin,) = [p for p in build(registry, serial=1)["plugins"] if p["id"] == "dice-pro"]
    assert plugin["releases"][0]["later_gb"] == 8
    with pytest.raises(IngestError, match="later_gb"):
        check_package(_plugin(tmp_path / "b"), listed)
    with pytest.raises(ValueError, match="later_gb"):
        check_package(_plugin(tmp_path / "c", extra="[data]\nlater_gb = 0.5\n"))
