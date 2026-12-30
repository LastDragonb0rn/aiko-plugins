from conftest import plugin_file, version_file, write

from aiko_registry.index import build


def test_index_is_deterministic_newest_first_and_drops_revoked(registry):
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    for v, api in (
        ("1.0.0", ">=1.0,<2.0"),
        ("1.10.0", ">=1.9,<2.0"),
        ("1.2.0", ">=1.0,<2.0"),
    ):
        version = {**version_file("dice-pro", v), "aiko_api": api}
        write(registry / f"plugins/dice-pro/versions/{v}.json", version)
    (registry / "revocations.json").write_text(
        '{"revoked": [{"id": "dice-pro", "version": "1.2.0", "reason": "steals tokens"}]}'
    )
    index = build(registry, serial=7)
    assert index == build(registry, serial=7)
    assert index["serial"] == 7
    (plugin,) = index["plugins"]
    assert [r["version"] for r in plugin["releases"]] == ["1.10.0", "1.0.0"]
    assert plugin["tier"] == "community"
    assert index["revoked"] == [
        {"id": "dice-pro", "version": "1.2.0", "reason": "steals tokens"}
    ]


def test_only_the_newest_release_of_each_core_range_is_listed(registry):
    """An index that keeps every old release grows with each update (aisuka E34)."""
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    old, new = ">=1.0,<2.0", ">=1.16,<2.0"
    for v, api in (("1.0.0", old), ("1.1.0", old), ("1.2.0", new), ("1.3.0", new)):
        version = {**version_file("dice-pro", v), "aiko_api": api}
        write(registry / f"plugins/dice-pro/versions/{v}.json", version)
    (plugin,) = build(registry, serial=1)["plugins"]
    # A Core with SDK 1.10 still finds the one it can run.
    assert [r["version"] for r in plugin["releases"]] == ["1.3.0", "1.1.0"]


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


def test_category_reaches_the_index_and_defaults_to_other(registry):
    write(
        registry / "plugins/dice-pro/plugin.json",
        plugin_file("dice-pro", category="fun"),
    )
    write(
        registry / "plugins/dice-pro/versions/1.0.0.json",
        version_file("dice-pro", "1.0.0"),
    )
    write(registry / "plugins/coin/plugin.json", plugin_file("coin"))
    write(registry / "plugins/coin/versions/1.0.0.json", version_file("coin", "1.0.0"))
    shelves = {p["id"]: p["category"] for p in build(registry, serial=1)["plugins"]}
    assert shelves == {"dice-pro": "fun", "coin": "other"}


def test_multiplayer_games_are_marked_in_the_index(registry):
    # NZ 2026-12-18: games friends and their companions can join get a badge.
    write(
        registry / "plugins/poker/plugin.json", plugin_file("poker", multiplayer=True)
    )
    write(
        registry / "plugins/poker/versions/1.0.0.json", version_file("poker", "1.0.0")
    )
    write(registry / "plugins/coin/plugin.json", plugin_file("coin"))
    write(registry / "plugins/coin/versions/1.0.0.json", version_file("coin", "1.0.0"))
    marks = {
        p["id"]: p.get("multiplayer") for p in build(registry, serial=1)["plugins"]
    }
    assert marks == {"poker": True, "coin": None}


def test_wishes_reach_the_index_when_given(registry):
    write(
        registry / "plugins/vault/plugin.json",
        plugin_file("vault", wishes={"en": ["keep my passwords"]}),
    )
    write(
        registry / "plugins/vault/versions/1.0.0.json", version_file("vault", "1.0.0")
    )
    write(registry / "plugins/coin/plugin.json", plugin_file("coin"))
    write(registry / "plugins/coin/versions/1.0.0.json", version_file("coin", "1.0.0"))
    plugins = {p["id"]: p for p in build(registry, serial=1)["plugins"]}
    assert plugins["vault"]["wishes"] == {"en": ["keep my passwords"]}
    assert "wishes" not in plugins["coin"]
