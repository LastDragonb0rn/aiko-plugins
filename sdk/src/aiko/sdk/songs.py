# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Her singing, for a plugin that brings it (SDK 1.28, roadmap E24).

A plugin that declares `songs = ["sing"]` in its manifest's `[permissions]`
gets `ctx.songs`: it may have her sing a song from her library (in the app's
player, or in her own voice in a call), put a finished recording into that
library, and show in the app's list of songs which ones are on their way. It
cannot change or remove a song that is there already. The app shows songs
only while a plugin with an app on the songs shelf is on.

Works only inside Core, not in a sandbox.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class SingingVoice:
    """The voice of the character she is now."""

    #: The voice's id, which a recording is kept under.
    id: str
    #: The character's name.
    name: str
    #: A few seconds of that voice speaking calmly, or None when Core has none.
    sample: Path | None
    #: The language she speaks now: "ru", "uk", "en"...
    language: str = ""


class SongBackend(Protocol):
    async def sing(self, params: Any, song: str) -> dict[str, Any]: ...

    async def stop(self, params: Any) -> dict[str, Any]: ...

    def voice(self) -> SingingVoice | None: ...

    def knows(self, title: str, artist: str, voice: str) -> bool: ...

    def add(self, sound: Path, title: str, artist: str, voice: str) -> str: ...

    def learning(self, songs: list[dict[str, Any]]) -> None: ...


class Songs:
    """`ctx.songs`: the library she sings from."""

    def __init__(self, backend: SongBackend):
        self._backend = backend

    async def sing(self, params: Any, song: str = "") -> dict[str, Any]:
        """Have her sing, from a tool of the plugin; the song starts when she stops talking.

        Args:
            params: The tool call's `params`.
            song: The song's name as it was said, or empty for one she chooses.

        Returns:
            `{"singing": title, "artist": artist}`, or `{"error": why}`; for a
            name she does not know also `songs`, the titles she does.
        """
        return await self._backend.sing(params, song)

    async def stop(self, params: Any) -> dict[str, Any]:
        """Stop the song that plays: `{"stopped": bool}`, or `{"error": why}`."""
        return await self._backend.stop(params)

    def voice(self) -> SingingVoice | None:
        """The current character's voice; None when the character has none of their own."""
        return self._backend.voice()

    def knows(self, title: str, artist: str = "", *, voice: str) -> bool:
        """Whether the library holds this song in this voice."""
        return self._backend.knows(title, artist, voice)

    def add(self, sound: Path | str, *, title: str, artist: str = "", voice: str) -> str:
        """Put a finished recording into the library; it can be sung at once.

        Args:
            sound: The recording: .mp3, .ogg, .opus, .flac or .wav. It is copied.
            title: The song's name.
            artist: Whose song it is.
            voice: The id of the voice it is sung in (`voice().id`).

        Returns:
            The song's id in the library.

        Raises:
            ValueError: No title, not a sound file, or she already sings it
                in this voice.
        """
        return self._backend.add(Path(sound), title, artist, voice)

    def learning(self, songs: list[dict[str, Any]]) -> None:
        """Say which songs are on their way; the app shows them in the list of songs.

        Args:
            songs: The whole list each time, [] for none. Each is `{"id",
                "title", "artist", "done"}`, `done` 0..1 or None while it
                waits, and may have `left_s`, seconds to go. The cross on a
                row sends `{"op": "cancel", "id": id}` to the plugin's app on
                the songs shelf (`add_app(..., shelf="songs")`).
        """
        self._backend.learning(songs)
