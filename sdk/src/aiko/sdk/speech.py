# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Her hearing and voice on another computer, brought by a plugin (SDK 1.39).

A plugin that declares `speech = ["serve"]` in its manifest's `[permissions]`
gets `ctx.speech`: it starts a speech server somewhere (a rented computer,
another PC at home) and hands Core its address. The server speaks the OpenAI
audio API: `POST /v1/audio/transcriptions` and `POST /v1/audio/speech` with
raw 16-bit PCM.

Say once, in `register()`, what may live there (`claim`). Every conversation
then asks Core before each phrase where that part is now, so the server may
come and go in the middle of a talk: while none serves, she hears and speaks
with what runs at home.
"""

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

#: The parts a plugin can bring.
PARTS = ("hearing", "voice")

#: Called, with nothing, when somebody starts to talk to her.
VisitorListener = Callable[[], Awaitable[None]]


class SpeechBackend(Protocol):
    def claim(self, parts: tuple[str, ...]) -> None: ...

    def serve(self, url: str, key: str, hearing: str, voice: str, speaker: str) -> None: ...

    def stop(self) -> None: ...

    def on_visitor(self, listener: VisitorListener) -> None: ...

    def talking(self) -> int: ...

    def wanted(self) -> dict[str, Any]: ...

    def models(self) -> list[dict[str, Any]]: ...

    def voice_packs(self) -> bytes: ...


class SpeechPlace:
    """`ctx.speech`: where her hearing and voice are, when not at home."""

    def __init__(self, backend: SpeechBackend):
        self._backend = backend

    def claim(self, *parts: str) -> None:
        """Say which of "hearing" and "voice" this plugin may bring; none takes the claim back.

        Applies from the next conversation.

        Raises:
            ValueError: A part that is neither.
        """
        unknown = [p for p in parts if p not in PARTS]
        if unknown:
            raise ValueError(f"no such part: {', '.join(unknown)}; there are {', '.join(PARTS)}")
        self._backend.claim(parts)

    def serve(
        self, url: str, key: str = "", *, hearing: str = "", voice: str = "", speaker: str = ""
    ) -> None:
        """Point her at a server that answers now; used from the next phrase.

        Args:
            url: Its base address, up to and with `/v1`.
            key: Sent as `Authorization: Bearer <key>`; empty for none.
            hearing: The model name to ask for when hearing; empty when this
                server does not hear.
            voice: The model name to ask for when speaking; empty likewise.
            speaker: The voice to ask for; empty for the character's own.

        Raises:
            ValueError: Not an http(s) address, or a part that was not claimed.
        """
        if not url.startswith(("https://", "http://")):
            raise ValueError("url must start with https:// or http://")
        self._backend.serve(url.rstrip("/"), key, hearing, voice, speaker)

    def stop(self) -> None:
        """The server is going away: she is back at home from the next phrase."""
        self._backend.stop()

    def on_visitor(self, listener: VisitorListener) -> None:
        """Be told when somebody starts to talk to her.

        Not in quiet hours and not for a test call. What starts a server that
        costs money should do so here only if the person said it may.
        """
        self._backend.on_visitor(listener)

    @property
    def talking(self) -> int:
        """How many conversations are open now; 0 for long enough is idle."""
        return self._backend.talking()

    @property
    def wanted(self) -> dict[str, Any]:
        """What the person chose, for a server to match.

        `hearing` (the engine, e.g. "gigaam" or "whisper"), `language` (the
        language spoken to her, e.g. "ru"), `voice` (the character's stock
        voice), `cloned` (its cloned voice's pack, or "") and `names` (the
        models at home as a person reads them: `{"hearing": "GigaAM v4",
        "voice": "TeraTTS v2", "brain": "Claude CLI"}`).
        """
        return self._backend.wanted()

    @property
    def models(self) -> list[dict[str, Any]]:
        """What could hear and speak the language she is spoken to in now, best first.

        From Aiko's own catalogue, the one the app's setup offers from, so a
        plugin keeps no second list: `id`, `part` ("hearing" or "voice"),
        `name`, `author`, `url`, `licence` and `vram_gb`. Run the ones your
        server knows by `id`; when the language changes, so does this.
        """
        return self._backend.models()

    def voice_packs(self) -> bytes:
        """Her cloned voices as a gzipped tar of `<name>/voice.yaml` and clips; empty for none.

        They are recordings: send them only to a server of the person's own.
        """
        return self._backend.voice_packs()
