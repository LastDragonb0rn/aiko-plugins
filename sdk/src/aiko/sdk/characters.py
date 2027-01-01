# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""New characters and keyword notes from a plugin (SDK 1.12, roadmap E22).

A plugin that declares `characters = ["add"]` in its manifest's
`[permissions]` gets `ctx.characters`: it may add a character (a persona of
the person's own, built on Aiko's, and a profile that picks it), update or
remove the ones it added, and list them. It can never touch a bundled
character or one the person wrote.

`memory = ["notes"]` gives `ctx.notes`: keyword notes (E10), the short
notes she is reminded of when a keyword comes up in a conversation, which a
plugin can add and remove (its own only).

Both work only inside Core, not in a sandbox.
"""

from typing import Any, Protocol


class CharacterBackend(Protocol):
    def add(self, character_id: str, **fields: Any) -> dict[str, str]: ...

    def remove(self, character_id: str) -> bool: ...

    def list(self) -> list[dict[str, str]]: ...


class Characters:
    """`ctx.characters`: characters this plugin adds."""

    def __init__(self, backend: CharacterBackend):
        self._backend = backend

    def add(
        self,
        character_id: str,
        *,
        name: str,
        instruction: str,
        greeting: str = "",
        aliases: "list[str] | tuple[str, ...]" = (),
        gender: str = "female",
        source: str = "",
        voice: str = "",
        orb: str = "",
        bundled: bool = False,
    ) -> dict[str, str]:
        """Add a character, or update one this plugin added with that id.

        Args:
            character_id: Its id, also its profile's name: a-z, 0-9, '-', '_'.
            name: What she is called.
            instruction: Who she is, in full (her system instruction). Her
                replies are spoken, so it should say: no emoji, lists or markup.
            greeting: What she says first in a new conversation.
            aliases: Other names she answers to.
            gender: `female` or `male`.
            source: Where it came from, shown to the person (a file name).
            voice: Her voice at home (SDK 1.39): `ru_f1`, `ru_f2`, `ru_f3`
                (female), `ru_m1`, `ru_m2`, `ru_m5`, `eng_m4` (male). Empty: Aiko's.
            orb: The colour of her orb, `#rrggbb` (SDK 1.39). Empty: the theme's.
            bundled: Your plugin ships this character (SDK 1.39): call `add`
                in `register` each time. What the person changed in it stays,
                and one they deleted does not come back until they install
                the plugin again.

        Returns:
            {"id", "name", "plugin", "source"}; the person switches to it as
            the profile `id`. Empty when it is `bundled` and the person deleted it.

        Raises:
            ValueError: A bad id, an id taken by another character, or no
                name or instruction, no such voice, or a bad colour.
        """
        return self._backend.add(
            character_id,
            name=name,
            instruction=instruction,
            greeting=greeting,
            aliases=list(aliases),
            gender=gender,
            source=source,
            voice=voice,
            orb=orb,
            bundled=bundled,
        )

    def remove(self, character_id: str) -> bool:
        """Remove a character this plugin added, with its profile."""
        return self._backend.remove(character_id)

    def list(self) -> list[dict[str, str]]:
        """The characters this plugin added."""
        return self._backend.list()


class NoteBackend(Protocol):
    def add(self, text: str, keywords: list[str]) -> int: ...

    def remove(self, note_id: int) -> bool: ...


class KeywordNotes:
    """`ctx.notes`: keyword notes this plugin adds (E10)."""

    def __init__(self, backend: NoteBackend):
        self._backend = backend

    def add(self, text: str, keywords: "list[str] | tuple[str, ...]") -> int:
        """Add a note she is reminded of when one of `keywords` comes up; returns its id."""
        return self._backend.add(text, list(keywords))

    def remove(self, note_id: int) -> bool:
        """Remove a note by id (one this plugin added)."""
        return self._backend.remove(note_id)
