# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""The screen she sees, for plugins (SDK 1.7).

A plugin that declares `screen = ["look"]` in its manifest's `[permissions]`
gets `ctx.screen`: a picture of the screen when it asks, which game is in
front, and the games installed on the PC. The screen is the gaming PC's when
the desktop app there shows it to her (its screen agent), otherwise the one
Core runs on, the same choice her own eyes make (`vision_source`).
"""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Shot:
    """One look at the screen: a JPEG, downscaled to at most `max_width`."""

    jpeg: bytes
    width: int
    height: int


class ScreenBackend(Protocol):
    """What Core puts behind `ScreenView`."""

    @property
    def connected(self) -> bool: ...

    @property
    def pc_name(self) -> str: ...

    @property
    def playing(self) -> dict[str, Any] | None: ...

    @property
    def games(self) -> list[dict[str, Any]]: ...

    async def look(self, max_width: int, quality: int) -> "Shot | str": ...


class ScreenView:
    """`ctx.screen`: look at the screen, see which game is in front."""

    def __init__(self, backend: ScreenBackend):
        self._backend = backend
        #: Why the last look saw nothing, or "".
        self.blind = ""

    @property
    def remote(self) -> bool:
        """Whether the gaming PC's screen agent is connected (else Core's own screen)."""
        return self._backend.connected

    @property
    def pc_name(self) -> str:
        """The gaming PC's name, or "" when its agent is not connected."""
        return self._backend.pc_name

    @property
    def playing(self) -> dict[str, Any] | None:
        """The installed game in front: {"name", "store", "id", "folder"}, or None."""
        return self._backend.playing

    @property
    def games(self) -> list[dict[str, Any]]:
        """The Steam, Epic and GOG games installed on the gaming PC."""
        return self._backend.games

    async def look(self, *, max_width: int = 768, quality: int = 70) -> Shot | None:
        """Take a picture of the screen now.

        Returns:
            The picture, or None when there is nothing she may see (no PC
            connected, the screen kept private); `blind` then says why.
        """
        result = await self._backend.look(max_width, quality)
        if isinstance(result, Shot):
            self.blind = ""
            return result
        self.blind = result
        return None
