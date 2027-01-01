"""Mortimer, a would-be dark lord: a whole character in a plugin (SDK 1.40).

To make a character of your own, copy this folder, give the plugin another id
and change two things: who the character is (`character.txt`) and the lines
below (name, voice, colour, first words).
"""

from pathlib import Path

from aiko.sdk import PluginContext

CHARACTER_ID = "mortimer"


def register(ctx: PluginContext) -> None:
    # Called at every start. `bundled` keeps what the person changed in him,
    # and does not bring him back after they deleted him.
    ctx.characters.add(
        CHARACTER_ID,
        bundled=True,
        name="Mortimer",
        instruction=(Path(__file__).parent / "character.txt").read_text(encoding="utf-8"),
        greeting="А, вот и мой единственный соратник! Без тебя в этом доме и тьма не та.",
        # Every form of the name people say to him, in each language.
        aliases=[
            "Мортимер",
            "Mortimer",
            "Мортімер",
            "Мортимера",
            "Мортимеру",
            "Мортимером",
            "Мортимере",
        ],
        gender="male",
        # A low voice that comes with Aiko, so there is no recording in the package.
        voice="eng_m4",
        orb="#e0486e",
    )
