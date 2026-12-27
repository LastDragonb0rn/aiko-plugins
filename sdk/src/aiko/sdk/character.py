# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""The character's grammatical gender, for a plugin's words about her (SDK 1.15).

Russian and Ukrainian mark gender in the past tense and on short adjectives
("ты сама нажала" / "ты сам нажал"), and the owner may switch to a male
character (Jarvis). A plugin writes such text once, with `{female|male}`
choices, female first: "ты {сама|сам} нажа{ла|л}". Core resolves the choices
for the active character in what a plugin sends through `ctx.publish` and
`ctx.tell_owner`, and in a game's title and pitch (`ctx.add_game`), each time
the text is used. `gendered` does the same for any other text.
"""

import re

# Both forms of a word, `{female|male}`, as in the persona's own texts.
_CHOICE = re.compile(r"\{([^{}|\n]*)\|([^{}|\n]*)\}")


def character_gender() -> str:
    """`"female"` or `"male"`: the active character's grammatical gender.

    Outside Core (a plugin's own tests, or a sandboxed plugin, which cannot
    see Core) it is "female"; a sandboxed plugin writes the choices into the
    text it sends, and Core resolves them.
    """
    try:
        from companion.overlay import api
    except ImportError:
        return "female"
    try:
        return "male" if api.persona_gender() == "male" else "female"
    except Exception:  # noqa: BLE001 - no settings yet: the original character
        return "female"


def gendered(text: str, gender: str | None = None) -> str:
    """`text` with every `{female|male}` choice resolved.

    Args:
        text: Text with choices such as "ты {сама|сам} нажа{ла|л}".
        gender: "female" or "male"; the active character's when left out.
            Anything other than "male" keeps the first (female) form.
    """
    text = str(text)
    if "{" not in text:  # Most texts: the character's file is not read for them (C274).
        return text
    if gender is None:
        gender = character_gender()
    pick = 2 if str(gender).strip().lower() == "male" else 1
    return _CHOICE.sub(lambda m: m.group(pick), text)
