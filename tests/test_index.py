from conftest import plugin_file, version_file, write

from aiko_registry.index import build


def test_index_is_deterministic_newest_first_and_drops_revoked(registry):
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    for v in ("1.0.0", "1.10.0", "1.2.0"):
        write(registry / f"plugins/dice-pro/versions/{v}.json", version_file("dice-pro", v))
    (registry / "revocations.json").write_text(
        '{"revoked": [{"id": "dice-pro", "version": "1.2.0", "reason": "steals tokens"}]}'
    )
    index = build(registry, serial=7)
    assert index == build(registry, serial=7)
    assert index["serial"] == 7
    (plugin,) = index["plugins"]
    assert [r["version"] for r in plugin["releases"]] == ["1.10.0", "1.0.0"]
    assert plugin["tier"] == "community"
    assert index["revoked"] == [{"id": "dice-pro", "version": "1.2.0", "reason": "steals tokens"}]


def test_official_tier_and_unreleased_plugins(registry):
    write(
        registry / "plugins/chess/plugin.json",
        plugin_file("chess", repo="LastDragonb0rn/aiko-plugins"),
    )
    assert build(registry, serial=1)["plugins"] == []  # nothing released yet
    v = version_file("chess", "1.1.0")
    v["release"]["repo"] = "LastDragonb0rn/aiko-plugins"
    write(registry / "plugins/chess/versions/1.1.0.json", v)
    assert build(registry, serial=1)["plugins"][0]["tier"] == "official"
