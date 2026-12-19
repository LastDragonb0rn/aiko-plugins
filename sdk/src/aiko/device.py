# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""What a plugin's device part sees (SDK 1.7).

A plugin with `entry.device = "my_part:register"` in its manifest keeps that
module in `<plugin>/device/`. Core sends it to the PC the desktop app runs on,
where the app's screen agent imports it and calls `register(ctx)` with a
`DeviceContext`. It runs there, next to the game: it may start programs,
press keys, download what it needs into `ctx.data_dir`, and talks to the
plugin's server part through `ctx.send` / `ctx.on_message` (the server side is
`ctx.device` in `aiko.sdk`).

Only the standard library and `loguru` are there for it: the agent is small on
purpose. Anything heavier the part downloads for itself, with
`ctx.status(...)` telling the person how far it got.

    def register(ctx):
        async def handle(message):
            if message.get("do") == "hello":
                await ctx.send({"said": "hi"})

        ctx.on_message(handle)
        ctx.on_disconnect(lambda: stop_everything())
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

if TYPE_CHECKING:
    from loguru import Logger

#: The device API this agent offers. A plugin states nothing about it yet:
#: it moves with the SDK (`aiko.sdk.API_VERSION`).
DEVICE_API_VERSION = "1.0"

Handler = Callable[[dict[str, Any]], Awaitable[None] | None]
Callback = Callable[[], Awaitable[None] | None]
Sender = Callable[[dict[str, Any]], Awaitable[None]]


@dataclass
class DeviceContext:
    """A device part's handle on the PC it runs on and on its server part."""

    plugin_id: str
    version: str
    #: A folder that is kept between versions, for downloads and settings.
    data_dir: Path
    _send: Sender
    handlers: list[Handler] = field(default_factory=list)
    disconnect_handlers: list[Callback] = field(default_factory=list)
    unload_handlers: list[Callback] = field(default_factory=list)
    #: Executables (`game.exe`) whose window the screen agent may show while
    #: the person keeps the screen to some games only (`--only`).
    windows: set[str] = field(default_factory=set)

    @property
    def log(self) -> Logger:
        """A logger whose lines are tagged with the plugin's id."""
        return logger.bind(plugin=self.plugin_id)

    def on_message(self, handler: Handler) -> None:
        """Hear every message the server part sends."""
        self.handlers.append(handler)

    def on_disconnect(self, handler: Callback) -> None:
        """Be told when the connection to Core drops (nobody can stop you then)."""
        self.disconnect_handlers.append(handler)

    def on_unload(self, handler: Callback) -> None:
        """Be told when this part is replaced or removed: stop what it started."""
        self.unload_handlers.append(handler)

    async def send(self, data: dict[str, Any]) -> None:
        """Send the server part a message (any JSON object)."""
        await self._send({"type": "plugin", "id": self.plugin_id, "data": data})

    async def status(
        self, text: str | dict[str, str], *, progress: float | None = None, error: bool = False
    ) -> None:
        """Say what this part is doing, for the plugin's card in the app.

        Args:
            text: One short line: a string, or {"en", "uk", "ru", "es", "ja"} for the
                app's language (English first); "" clears it.
            progress: 0..1 for a progress bar (a download), None for none.
            error: Show it as a problem.
        """
        texts = _texts(text)
        await self._send(
            {
                "type": "plugin-status",
                "id": self.plugin_id,
                "text": texts.get("en", ""),
                "texts": texts,
                "progress": progress,
                "error": error,
            }
        )

    def show_window(self, executable: str | None, *, shown: bool = True) -> None:
        """Let the screen agent show (or stop showing) one program's window.

        For a part that runs a program she has to watch: while the person
        keeps the screen to some games only, that program's window is shown
        too.
        """
        if not executable:
            return
        name = executable.strip().lower()
        if shown:
            self.windows.add(name)
        else:
            self.windows.discard(name)


def _texts(text: str | dict[str, str]) -> dict[str, str]:
    """A status line in en/uk/ru; a plain string is used for all three; {} clears."""
    if isinstance(text, str):
        text = {"en": text}
    english = str(text.get("en") or "").strip()[:300]
    if not english:
        return {}
    return {
        lang: str(text.get(lang) or english).strip()[:300]
        for lang in ("en", "uk", "ru", "es", "ja")
    }
