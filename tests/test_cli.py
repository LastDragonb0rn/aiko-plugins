"""The aiko-registry command line, end to end on a scratch registry."""

import json
import shutil
from pathlib import Path

import pytest
from conftest import ROOT, plugin_file, version_file, write

from aiko_registry import RATINGS_SCHEMA
from aiko_registry import __main__ as cli
from aiko_registry.sign import generate


def run(registry: Path, *args: str) -> int:
    return cli.main(["--root", str(registry), *args])


def own_key(registry: Path, monkeypatch) -> None:
    """Swap the registry's keys for a fresh pair whose private half is in the env."""
    private, public = generate()
    keys = {"active": "test-key", "keys": [{"keyid": "test-key", "public_key": public}]}
    (registry / "keys" / "index-keys.json").write_text(json.dumps(keys))
    monkeypatch.setenv(cli.SIGNING_KEY_ENV, private)


def test_validate_passes_a_good_listing_and_fails_a_broken_one(registry, capsys):
    write(registry / "plugins" / "dice-pro" / "plugin.json", plugin_file("dice-pro"))
    write(
        registry / "plugins" / "dice-pro" / "versions" / "1.0.0.json",
        version_file("dice-pro", "1.0.0"),
    )
    assert run(registry, "validate") == 0
    assert "1 plugins, all listings valid" in capsys.readouterr().out
    write(registry / "plugins" / "dice-pro" / "plugin.json", {"schema": "nonsense"})
    assert run(registry, "validate") == 1
    assert "error:" in capsys.readouterr().err


def test_index_signed_and_checked(registry, tmp_path, monkeypatch, capsys):
    write(registry / "plugins" / "dice" / "plugin.json", plugin_file("dice"))
    write(registry / "plugins" / "dice" / "versions" / "1.0.0.json", version_file("dice", "1.0.0"))
    assert run(registry, "index", "--serial", "3") == 0
    unsigned = json.loads(capsys.readouterr().out)
    assert unsigned["signatures"] == [] and unsigned["signed"]["serial"] == 3

    own_key(registry, monkeypatch)
    out = tmp_path / "out" / "index.json"
    assert run(registry, "index", "--serial", "4", "--sign", "-o", str(out)) == 0
    assert run(registry, "check-index", str(out)) == 0
    assert "Signed index, serial 4, 1 plugins" in capsys.readouterr().out


def test_signing_without_the_key_is_an_error(registry, monkeypatch, capsys):
    monkeypatch.delenv(cli.SIGNING_KEY_ENV, raising=False)
    assert run(registry, "index", "--serial", "1", "--sign") == 1
    assert "is empty" in capsys.readouterr().err


def test_a_forged_index_is_refused(registry, tmp_path, capsys):
    forged = tmp_path / "forged.json"
    forged.write_text(json.dumps({"signatures": [], "signed": {"serial": 1, "plugins": []}}))
    assert run(registry, "check-index", str(forged)) == 1
    assert "error:" in capsys.readouterr().err


def test_ratings_signed_with_their_own_context(registry, tmp_path, monkeypatch, capsys):
    own_key(registry, monkeypatch)
    counted = {"schema": RATINGS_SCHEMA, "plugins": {"dice": {"up": 3, "down": 0}}}
    asked = {}

    def fake_ratings(root, create=False):
        asked["create"] = create
        return counted

    monkeypatch.setattr(cli, "ratings", fake_ratings)
    out = tmp_path / "ratings.json"
    assert run(registry, "ratings", "--sign", "--create-discussions", "-o", str(out)) == 0
    assert asked["create"] is True
    assert "1 plugins rated" in capsys.readouterr().out
    assert run(registry, "check-index", str(out)) == 0
    assert "Signed ratings, 1 plugins" in capsys.readouterr().out


def test_official_pending_lists_unlisted_versions_and_checks_folder_names(registry, capsys):
    shutil.copytree(ROOT / "official" / "dice", registry / "official" / "dice")
    assert run(registry, "official-pending") == 0
    pending = json.loads(capsys.readouterr().out)
    assert [p["id"] for p in pending] == ["dice"]
    assert pending[0]["tag"] == f"dice-v{pending[0]['version']}"
    shutil.move(registry / "official" / "dice", registry / "official" / "dice2")
    assert run(registry, "official-pending") == 1
    assert "must be named after the id" in capsys.readouterr().err


def test_pack_writes_the_package(registry, tmp_path, capsys):
    out = tmp_path / "dice.aiko"
    assert run(registry, "pack", str(ROOT / "official" / "dice"), "-o", str(out)) == 0
    assert out.stat().st_size > 0
    assert f"Wrote {out}" in capsys.readouterr().out
    assert run(registry, "pack", str(tmp_path / "nowhere")) == 1


def test_ingest_and_verify_report_what_they_did(registry, monkeypatch, capsys):
    written = registry / "plugins" / "dice" / "versions" / "1.0.0.json"
    monkeypatch.setattr(cli, "ingest", lambda root, repo, tag, plugin_id=None: [written])
    assert run(registry, "ingest", "someone/aiko-dice", "v1.0.0", "--plugin", "dice") == 0
    assert "Wrote plugins/dice/versions/1.0.0.json" in capsys.readouterr().out

    seen = {}

    def fake_verify(root, files, attest=True):
        seen["attest"] = attest
        return [] if files else ["dice 1.0.0: sha256 differs"]

    monkeypatch.setattr(cli, "verify", fake_verify)
    assert run(registry, "verify", "--no-attest", "a.json") == 0
    assert seen["attest"] is False
    assert "Every checked version matches" in capsys.readouterr().out
    assert run(registry, "verify") == 1
    assert "sha256 differs" in capsys.readouterr().err


def test_keygen_prints_a_pair_and_never_writes_it(registry, capsys):
    assert run(registry, "keygen") == 0
    out = capsys.readouterr().out
    assert out.startswith("public  ") and "private " in out


def test_a_command_is_required():
    with pytest.raises(SystemExit):
        cli.main([])
