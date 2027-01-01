"""Malikith, a would-be dark lord: a whole character in a plugin (SDK 1.40).

To make a character of your own, copy this folder, give the plugin another id
and change two things: who the character is (`character.txt`) and the lines
below (name, voice, colour, first words).
"""

from pathlib import Path

from aiko.sdk import PluginContext

# Never changes, whatever he is called: it is where the person's own changes to
# him and his memory of himself are kept (he was Mortimer until 1.1.0).
CHARACTER_ID = "mortimer"


def register(ctx: PluginContext) -> None:
    # Called at every start. `bundled` keeps what the person changed in him,
    # and does not bring him back after they deleted him.
    ctx.characters.add(
        CHARACTER_ID,
        bundled=True,
        name="Malikith",
        instruction=(Path(__file__).parent / "character.txt").read_text(encoding="utf-8"),
        greeting="А, вот и мой единственный соратник! Без тебя в этом доме и тьма не та.",
        # The spellings of his name. Core finds them at the start of a word, so
        # «Маликита» and «Маликиту» count too; a name that changes inside needs each form.
        aliases=[
            "Маликит",
            "Маликіт",
            # How people mishear it, and what speech recognition writes for it: an
            # unusual name often comes out in Latin letters or in two words. Say
            # yours aloud and read what Aiko heard.
            "Malikit",
            "Malekit",
            "Malikat",
            "Малекит",
            "Малекіт",
            "Мали Кит",
            "Маликид",
        ],
        gender="male",
        # A low voice that comes with Aiko, so there is no recording in the package.
        voice="eng_m4",
        orb="#e0486e",
    )
