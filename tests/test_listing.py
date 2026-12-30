from conftest import ROOT, plugin_file, version_file, write

from aiko_registry.listing import problems


def test_the_registry_itself_is_valid():
    assert problems(ROOT) == []


def test_a_good_listing_passes(registry):
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    write(
        registry / "plugins/dice-pro/versions/1.0.0.json",
        version_file("dice-pro", "1.0.0"),
    )
    assert problems(registry) == []


def test_every_language_is_required(registry):
    data = plugin_file("dice-pro", name={"en": "Dice", "uk": "", "ru": "Кубики"})
    write(registry / "plugins/dice-pro/plugin.json", data)
    assert any("name.uk" in p for p in problems(registry))


def test_artifact_must_come_from_the_plugins_own_release(registry):
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    bad = version_file("dice-pro", "1.0.0")
    bad["artifact"]["url"] = "https://evil.example/dice-pro-1.0.0.aiko"
    write(registry / "plugins/dice-pro/versions/1.0.0.json", bad)
    assert any("artifact.url must be" in p for p in problems(registry))


def test_release_repo_must_be_the_source_repo(registry):
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    bad = version_file("dice-pro", "1.0.0")
    bad["release"]["repo"] = "other/repo"
    write(registry / "plugins/dice-pro/versions/1.0.0.json", bad)
    assert any("release.repo" in p for p in problems(registry))


def test_reserved_ids_are_for_official_listings_only(registry):
    write(registry / "plugins/chess/plugin.json", plugin_file("chess"))
    assert any("reserved" in p for p in problems(registry))
    write(
        registry / "plugins/chess/plugin.json",
        plugin_file("chess", repo="LastDragonb0rn/aiko-plugins"),
    )
    assert not any("reserved" in p for p in problems(registry))


def test_licence_size_and_review_are_checked(registry):
    write(
        registry / "plugins/dice-pro/plugin.json",
        plugin_file("dice-pro", license="Proprietary"),
    )
    big = version_file("dice-pro", "1.0.0", review="trust me")
    big["artifact"]["size"] = 10**9
    write(registry / "plugins/dice-pro/versions/1.0.0.json", big)
    found = " ".join(problems(registry))
    assert "license" in found and "larger than" in found and "review" in found


def test_revocation_needs_a_reason_and_a_listed_version(registry):
    write(registry / "plugins/dice-pro/plugin.json", plugin_file("dice-pro"))
    write(
        registry / "plugins/dice-pro/versions/1.0.0.json",
        version_file("dice-pro", "1.0.0"),
    )
    (registry / "revocations.json").write_text(
        '{"revoked": [{"id": "dice-pro", "version": "1.0.0", "reason": ""},'
        ' {"id": "ghost", "version": "9", "reason": "x"}]}'
    )
    found = " ".join(problems(registry))
    assert "needs a reason" in found and "not a listed version" in found


def test_category_is_one_of_the_shelves(registry):
    write(
        registry / "plugins/dice-pro/plugin.json",
        plugin_file("dice-pro", category="weapons"),
    )
    write(
        registry / "plugins/dice-pro/versions/1.0.0.json",
        version_file("dice-pro", "1.0.0"),
    )
    assert any("category must be one of" in p for p in problems(registry))


def test_multiplayer_is_true_or_false(registry):
    write(
        registry / "plugins/dice-pro/plugin.json",
        plugin_file("dice-pro", multiplayer="yes"),
    )
    write(
        registry / "plugins/dice-pro/versions/1.0.0.json",
        version_file("dice-pro", "1.0.0"),
    )
    assert any("multiplayer must be true or false" in p for p in problems(registry))


def test_every_official_listing_speaks_spanish_and_japanese():
    """aisuka M240: the app speaks es/ja, and the store cards stayed English there.

    es and ja are optional for a listing (Core shows English without them), but
    every listing in this repository has them.
    """
    import json
    from pathlib import Path

    for file in sorted(
        (Path(__file__).parent.parent / "plugins").glob("*/plugin.json")
    ):
        data = json.loads(file.read_text(encoding="utf-8"))
        for field in ("name", "description"):
            for lang in ("es", "ja"):
                text = data[field].get(lang, "")
                assert text.strip(), f"{file.parent.name} {field}.{lang}"
                if field == "description":
                    assert text != data[field]["en"], (
                        f"{file.parent.name} {field}.{lang} is the English"
                    )


def test_wishes_are_optional_but_checked_when_present(registry):
    # A plugin may name the wishes it answers (E40); none is fine.
    write(
        registry / "plugins/password-box/plugin.json",
        plugin_file(
            "password-box", wishes={"en": ["keep my passwords"], "ru": ["хранить пароли"]}
        ),
    )
    write(
        registry / "plugins/password-box/versions/1.0.0.json", version_file("password-box", "1.0.0")
    )
    assert problems(registry) == []

    # A phrase that is empty, or a language that is not ours, is a problem.
    write(
        registry / "plugins/password-box/plugin.json",
        plugin_file("password-box", wishes={"en": [""]}),
    )
    assert any("wishes.en has an empty phrase" in p for p in problems(registry))

    write(
        registry / "plugins/password-box/plugin.json",
        plugin_file("password-box", wishes={"fr": ["x"]}),
    )
    assert any("wishes: 'fr' is not one of" in p for p in problems(registry))


def test_the_vault_can_only_come_from_us(registry):
    """aisuka E41: a look-alike must not take the id that will hold people's passwords."""
    write(registry / "plugins/vault/plugin.json", plugin_file("vault"))
    write(
        registry / "plugins/vault/versions/1.0.0.json", version_file("vault", "1.0.0")
    )
    assert any("'vault' is reserved" in p for p in problems(registry))
