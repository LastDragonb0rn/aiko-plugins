"""The list in parts (v2): a small signed root over parts named by their hash."""

import hashlib
import json

from conftest import plugin_file, version_file, write
from test_cli import own_key, run

from aiko_registry.parts import split, write_parts


def many(count: int, size: int = 100) -> list[dict]:
    return [{"id": f"p{n}", "text": "x" * size} for n in range(count)]


def index(plugins: list[dict], serial: int = 5) -> dict:
    return {"serial": serial, "plugins": plugins, "revoked": []}


def test_every_plugin_is_in_one_part_and_no_part_is_too_large():
    plugins = many(500)
    parts = split(plugins, limit=4000)
    assert len(parts) > 10
    assert all(len(part) <= 4000 for part in parts)
    listed = [p["id"] for part in parts for p in json.loads(part)["plugins"]]
    assert sorted(listed) == sorted(p["id"] for p in plugins)
    assert parts == split(list(reversed(plugins)), limit=4000)


def test_a_new_plugin_changes_only_its_own_part():
    before = set(split(many(500), limit=4000))
    after = set(split([*many(500), {"id": "one-more", "text": "y"}], limit=4000))
    # Its own part anew, or two when that one was full.
    assert 1 <= len(after - before) <= 2
    assert len(before - after) == 1


def test_a_plugin_larger_than_the_limit_stands_alone():
    big = {"id": "big", "text": "x" * 5000}
    parts = split([*many(3), big], limit=1000)
    assert [json.loads(p)["plugins"] for p in parts if len(p) > 1000] == [[big]]


def test_an_empty_store_has_no_parts(tmp_path):
    root = write_parts(index([]), tmp_path)
    assert root["parts"] == []


def test_the_root_names_each_part_by_its_hash(tmp_path):
    signed = index(many(50))
    signed["revoked"] = [{"id": "p1", "version": "1.0.0", "reason": "steals"}]
    root = write_parts(signed, tmp_path, limit=1500)
    assert root["schema"] == "aiko.registry.root/2"
    assert root["serial"] == 5 and root["revoked"] == signed["revoked"]
    assert root["count"] == 50
    for part in root["parts"]:
        data = (tmp_path / "parts" / f"{part['sha256']}.json").read_bytes()
        assert hashlib.sha256(data).hexdigest() == part["sha256"]
        assert len(data) == part["size"]
    assert len(list((tmp_path / "parts").iterdir())) == len(root["parts"])


def test_parts_are_signed_and_checked(registry, tmp_path, monkeypatch, capsys):
    write(registry / "plugins" / "dice" / "plugin.json", plugin_file("dice"))
    write(registry / "plugins" / "dice" / "versions" / "1.0.0.json", version_file("dice", "1.0.0"))
    own_key(registry, monkeypatch)
    out = tmp_path / "v2"
    assert run(registry, "parts", "--serial", "4", "--sign", "-o", str(out)) == 0
    assert run(registry, "check-index", str(out / "root.json")) == 0
    assert "Signed root, serial 4, 1 plugins in 1 parts" in capsys.readouterr().out

    # A root is no index and an index no root, even with a good signature.
    envelope = json.loads((out / "root.json").read_text())
    envelope["signed"]["schema"] = "aiko.registry.index/1"
    forged = tmp_path / "index.json"
    forged.write_text(json.dumps(envelope))
    assert run(registry, "check-index", str(forged)) == 1

    (part,) = (out / "parts").iterdir()
    part.write_bytes(part.read_bytes().replace(b"dice", b"mice"))
    assert run(registry, "check-index", str(out / "root.json")) == 1
    part.unlink()
    assert run(registry, "check-index", str(out / "root.json")) == 1
    assert "error:" in capsys.readouterr().err
