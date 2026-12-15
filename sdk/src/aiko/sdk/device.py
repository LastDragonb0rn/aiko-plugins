# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""A plugin's other half, on the PC the desktop app runs on (SDK 1.7).

A plugin with `entry.device` in its manifest has a `device/` folder too. Core
hands it to the desktop app's PC, where it runs next to the game, with that
PC's keyboard, mouse, programs and disk (see `aiko.device` for its side). The
server part reaches it with `ctx.device`:

    ctx.device.on_message(handle)          # what the PC part sends
    ctx.device.on_connection(changed)      # True when it starts there, False when it goes
    await ctx.device.send({"do": "it"})    # raises DeviceUnavailable when it is not there
"""

from collections.abc import Awaitable, Callable
from typing import Any, Protocol

__all__ = ["DeviceLink", "DeviceUnavailable"]


class DeviceUnavailable(RuntimeError):
    """The plugin's part on the desktop app's PC is not there to hear it."""


class DeviceBackend(Protocol):
    def listen(self, plugin_id: str, listener: Callable[[dict[str, Any]], Any]) -> None: ...

    def listen_connection(self, plugin_id: str, listener: Callable[[bool], Any]) -> None: ...

    def connected(self, plugin_id: str) -> bool: ...

    def state(self, plugin_id: str) -> Any: ...

    def pc_name(self) -> str: ...

    async def send(self, plugin_id: str, data: dict[str, Any]) -> None: ...


class DeviceLink:
    """`ctx.device`: the plugin's part on the desktop app's PC."""

    def __init__(self, plugin_id: str, backend: DeviceBackend):
        self._id = plugin_id
        self._backend = backend

    @property
    def connected(self) -> bool:
        """Whether the PC part is running now."""
        return self._backend.connected(self._id)

    @property
    def pc_name(self) -> str:
        """The name of the PC it runs on, or ""."""
        return self._backend.pc_name()

    @property
    def status(self) -> dict[str, Any] | None:
        """What it last said of itself (`text`, `progress`), or None when it is not there."""
        state = self._backend.state(self._id)
        return state.view() if state is not None else None

    def on_message(self, listener: Callable[[dict[str, Any]], Awaitable[None] | None]) -> None:
        """Hear every message the PC part sends."""
        self._backend.listen(self._id, listener)

    def on_connection(self, listener: Callable[[bool], Awaitable[None] | None]) -> None:
        """Hear the PC part start (True) and go away (False)."""
        self._backend.listen_connection(self._id, listener)

    async def send(self, data: dict[str, Any]) -> None:
        """Send the PC part a message (any JSON object).

        Raises:
            DeviceUnavailable: No desktop app PC is connected, or the part is
                not running there.
        """
        await self._backend.send(self._id, data)
