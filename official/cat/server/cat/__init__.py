"""A cat that lives with her.

Hunger and boredom grow with real time, also while nobody talks to her, and
the cat is kept in `$AIKO_HOME/plugin-data/cat/cat.json` so it outlives a
restart and goes with the plugin. Feeding, petting and playing are tools she calls when the person
asks; she can also tell how the cat is doing. A "Cat" tile shows its mood,
and a step lets a command feed it (say, every morning).
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from aiko.sdk import PluginContext
from pipecat.services.llm_service import FunctionCallParams

# Points per hour: a cat left alone is hungry in about 8 hours, bored in 4.
HUNGER_PER_H = 12.5
BOREDOM_PER_H = 25.0
FOODS = {"food": 45, "fish": 60, "treat": 20, "milk": 25}


def _path() -> Path:
    """In the plugin's own folder (`ctx.data_dir`), which Core deletes with the plugin."""
    home = Path(os.environ.get("AIKO_HOME") or Path.home() / ".aiko")
    return home / "plugin-data" / "cat" / "cat.json"


def _old_path() -> Path:
    """Where it was up to 1.0.3: beside the folder, so it stayed after a removal (CT5)."""
    return _path().parent.with_name("cat.json")


def _fresh(now: float) -> dict:
    return {"name": "", "hunger": 20.0, "boredom": 20.0, "affection": 50.0, "at": now, "born": now}


def load(now: float | None = None) -> dict:
    """The cat as it is now, with the time since it was last seen counted in."""
    now = time.time() if now is None else now
    cat = _fresh(now)
    for path in (_path(), _old_path()):
        try:
            cat = json.loads(path.read_text(encoding="utf-8"))
            break
        except (OSError, ValueError):
            continue
    hours = max(0.0, (now - float(cat.get("at", now))) / 3600)
    cat["hunger"] = min(100.0, float(cat.get("hunger", 0)) + HUNGER_PER_H * hours)
    cat["boredom"] = min(100.0, float(cat.get("boredom", 0)) + BOREDOM_PER_H * hours)
    cat["at"] = now
    return cat


def save(cat: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cat, ensure_ascii=False), encoding="utf-8")
    try:
        _old_path().unlink(missing_ok=True)
    except OSError:  # a sandboxed plugin may delete only in its own folder
        pass


def mood(cat: dict) -> str:
    """One word for how it is: hungry, bored, sleepy, happy or content."""
    if cat["hunger"] >= 70:
        return "hungry"
    if cat["boredom"] >= 70:
        return "bored"
    hour = time.localtime(cat["at"]).tm_hour
    if hour < 7 or hour >= 23:
        return "sleepy"
    if cat["affection"] >= 70 and cat["hunger"] < 40 and cat["boredom"] < 40:
        return "happy"
    return "content"


def view(cat: dict) -> dict:
    return {
        "name": cat["name"] or "(no name yet)",
        "mood": mood(cat),
        "hunger": round(cat["hunger"]),
        "boredom": round(cat["boredom"]),
        "affection": round(cat["affection"]),
        "note": "0-100; hunger and boredom grow with time, affection with care",
    }


def feed(food: str = "food", now: float | None = None) -> dict:
    cat = load(now)
    kind = food if food in FOODS else "food"
    full = cat["hunger"] < 10
    cat["hunger"] = max(0.0, cat["hunger"] - FOODS[kind])
    cat["affection"] = min(100.0, cat["affection"] + (1 if full else 5))
    save(cat)
    return {"fed": kind, "was_full": full, **view(cat)}


def pet(now: float | None = None) -> dict:
    cat = load(now)
    cat["affection"] = min(100.0, cat["affection"] + 8)
    cat["boredom"] = max(0.0, cat["boredom"] - 5)
    save(cat)
    return {"petted": True, **view(cat)}


def play(now: float | None = None) -> dict:
    cat = load(now)
    cat["boredom"] = max(0.0, cat["boredom"] - 50)
    cat["hunger"] = min(100.0, cat["hunger"] + 5)
    cat["affection"] = min(100.0, cat["affection"] + 4)
    save(cat)
    return {"played": True, **view(cat)}


async def cat_status(params: FunctionCallParams):
    """How YOUR own virtual cat, the one that lives with you, is doing: mood, hunger, boredom, affection.

    Only your cat. Never call it about a person's real pet: when someone says
    their cat is ill, that is their animal, and this tool knows nothing of it.
    """
    cat = load()
    save(cat)
    await params.result_callback(view(cat))


async def feed_cat(params: FunctionCallParams, food: str = "food"):
    """Feed your own cat (never a person's real pet).

    Args:
        food: "food", "fish", "treat" or "milk".
    """
    await params.result_callback(feed(food))


async def pet_cat(params: FunctionCallParams):
    """Pet your own cat (never a person's real pet)."""
    await params.result_callback(pet())


async def play_with_cat(params: FunctionCallParams):
    """Play with your own cat (a string, a laser dot): it gets less bored."""
    await params.result_callback(play())


async def name_cat(params: FunctionCallParams, name: str):
    """Give the cat a name, as the person said it.

    Args:
        name: The cat's new name.
    """
    cat = load()
    cat["name"] = name.strip()[:40]
    save(cat)
    await params.result_callback(view(cat))


# The tile in the app's languages; an older Core shows the English (D311).
_TILE_WORDS = {
    "en": {"hungry": "hungry", "bored": "bored", "sleepy": "sleepy", "happy": "happy", "content": "content",
           "hunger": "hunger", "boredom": "boredom"},
    "uk": {"hungry": "голодний", "bored": "нудьгує", "sleepy": "сонний", "happy": "щасливий", "content": "спокійний",
           "hunger": "голод", "boredom": "нудьга"},
    "ru": {"hungry": "голодный", "bored": "скучает", "sleepy": "сонный", "happy": "счастливый", "content": "спокойный",
           "hunger": "голод", "boredom": "скука"},
    "es": {"hungry": "con hambre", "bored": "aburrido", "sleepy": "con sueño", "happy": "feliz", "content": "tranquilo",
           "hunger": "hambre", "boredom": "aburrimiento"},
    "ja": {"hungry": "おなかすいた", "bored": "たいくつ", "sleepy": "ねむい", "happy": "ごきげん", "content": "のんびり",
           "hunger": "空腹", "boredom": "退屈"},
}  # fmt: skip


async def cat_tile() -> dict:
    """The "Cat" tile: its mood big, its name and the numbers under it."""
    cat = load()
    shown = view(cat)
    words = {}
    for language, said in _TILE_WORDS.items():
        parts = [cat["name"], f"{said['hunger']} {shown['hunger']}", f"{said['boredom']} {shown['boredom']}"]
        words[language] = {"value": said[shown["mood"]], "caption": " · ".join(p for p in parts if p)}
    return {**words["en"], "words": words}


def feed_step(value: str) -> str:
    """The "Feed the cat" command step: the value is the food, "food" by default."""
    done = feed((value or "food").strip().lower())
    return f"fed {done['fed']}, hunger now {done['hunger']}"


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    for tool in (cat_status, feed_cat, pet_cat, play_with_cat, name_cat):
        ctx.add_tool(tool)
    ctx.add_widget("mood", {"en": "Cat", "uk": "Кіт", "ru": "Кот", "es": "Gato", "ja": "猫"}, cat_tile)
    ctx.add_command_step(
        "feed",
        {"en": "Feed the cat", "uk": "Нагодувати кота", "ru": "Покормить кота", "es": "Dar de comer al gato", "ja": "猫にえさをあげる"},
        feed_step,
        hint="fish",
    )
