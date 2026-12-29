"""The cat plugin: time makes it hungry and bored, care fixes it, it is kept."""

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "official_cat", Path(__file__).resolve().parents[1] / "server" / "cat" / "__init__.py"
)
cat = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cat)

NOON = 1_765_540_800.0  # 2025-12-12 12:00 UTC: not night in any of our time zones' tests


def test_a_day_alone_makes_it_hungry_and_food_fixes_it(tmp_path, monkeypatch):
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))
    cat.save(cat._fresh(NOON))
    later = NOON + 10 * 3600
    assert cat.load(later)["hunger"] == 100.0
    fed = cat.feed("fish", now=later)
    assert fed["hunger"] == 40 and fed["fed"] == "fish"
    # Kept between restarts.
    assert round(cat.load(later)["hunger"]) == 40
    assert (tmp_path / "plugin-data" / "cat" / "cat.json").is_file()


def test_playing_and_petting_change_its_mood(tmp_path, monkeypatch):
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))
    monkeypatch.setattr(cat, "mood", cat.mood)
    cat.save(cat._fresh(NOON))
    bored = cat.load(NOON + 3 * 3600)
    assert bored["boredom"] >= 70 and cat.mood(bored) == "bored"
    played = cat.play(now=NOON + 3 * 3600)
    assert played["boredom"] < 70 and played["mood"] != "bored"
    before = played["affection"]
    assert cat.pet(now=NOON + 3 * 3600)["affection"] == before + 8


def test_an_unknown_food_is_ordinary_food_and_the_step_reports(tmp_path, monkeypatch):
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))
    assert cat.feed("pizza")["fed"] == "food"
    assert cat.feed_step("").startswith("fed food")


def test_the_tools_say_it_is_her_own_cat_not_the_persons_pet():
    """aisuka C102 (after #18): told «у меня кот заболел», she called
    cat_status and said «гляну, что там с ним»."""
    import inspect

    assert "never call it about a person's real pet" in " ".join(
        inspect.getdoc(cat.cat_status).lower().split()
    )


def test_the_tile_speaks_the_apps_languages(tmp_path, monkeypatch):
    """aisuka D311: the tile said «content · (no name yet)» in every language."""
    import asyncio

    monkeypatch.setenv("AIKO_HOME", str(tmp_path))
    tile = asyncio.run(cat.cat_tile())
    assert set(tile["words"]) == {"en", "uk", "ru", "es", "ja"}
    assert tile["words"]["uk"]["caption"] == "голод 20 · нудьга 20"
    assert tile["value"] == tile["words"]["en"]["value"] and "no name" not in tile["caption"]
    keys = [set(said) for said in cat._TILE_WORDS.values()]
    assert all(k == keys[0] for k in keys)


def test_it_lives_in_its_own_folder_and_an_older_cat_moves_in(tmp_path, monkeypatch):
    """CT5: the file lay beside the folder Core deletes, so a removed plugin left its cat behind."""
    import json

    monkeypatch.setenv("AIKO_HOME", str(tmp_path))
    old = tmp_path / "plugin-data" / "cat.json"
    old.parent.mkdir(parents=True)
    old.write_text(json.dumps({**cat._fresh(NOON), "name": "Whiskers"}), encoding="utf-8")
    assert cat.load(NOON)["name"] == "Whiskers"
    cat.pet(now=NOON)
    assert cat.load(NOON)["name"] == "Whiskers"
    assert [f.relative_to(tmp_path).as_posix() for f in tmp_path.rglob("*.json")] == ["plugin-data/cat/cat.json"]
