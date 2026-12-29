# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Watching a person play, for a plugin that has the picture (SDK 1.30).

A plugin that declares `screen = ["watch"]` in its manifest's `[permissions]`
gets `ctx.watch`. The plugin knows which game is on and when something
happened in it; what is worth saying, how often and when to keep quiet is
Core's, the same for every game (`docs/COMMENTARY.md`). She looks from time to
time by herself too, at whatever she is shown.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

#: How much she talks while she watches: only the most important, what helps,
#: more hints, or remarks on whatever changes.
Talk = Literal["rare", "normal", "often", "commentary"]

#: More pictures of one moment than this are not looked at.
MOST_PICTURES = 4


@dataclass(frozen=True)
class Match:
    """One finished match of the person's, as she saw it (`ctx.on_match`, SDK 1.33).

    Only text, and only what was read off the screen: what she could not read
    is not there. Nobody else's name is in it.
    """

    #: The game's name.
    game: str
    #: How it ended, one short phrase; "" when the results could not be read.
    result: str = ""
    #: When its results were seen, seconds since the epoch.
    ended: float = 0.0
    #: How long it went on, or None.
    minutes: int | None = None
    #: What the game's pack asks for under `# Record`, by the names it gives there.
    fields: Mapping[str, str] = field(default_factory=dict)


class WatchBackend(Protocol):
    """What Core puts behind `GameWatch`."""

    @property
    def ready(self) -> bool: ...

    @property
    def game(self) -> str: ...

    @property
    def talk(self) -> str: ...

    async def set_talk(self, talk: str) -> str: ...

    async def start(self, game: str, params: Any) -> str: ...

    async def stop(self) -> None: ...

    async def moment(self, pictures: list[tuple[bytes, float]]) -> bool: ...


class GameWatch:
    """`ctx.watch`: she watches the person play, and helps when it matters."""

    def __init__(self, backend: WatchBackend):
        self._backend = backend

    @property
    def ready(self) -> bool:
        """Whether she can watch at all: False while her eyes are off."""
        return self._backend.ready

    @property
    def game(self) -> str:
        """The game she watches now, or ""."""
        return self._backend.game

    @property
    def talk(self) -> str:
        """How much she talks in games now (`Talk`), the person's own setting."""
        return self._backend.talk

    async def set_talk(self, talk: Talk) -> str:
        """Change how much she talks in games, when the person asked for it.

        Returns:
            The level in force.

        Raises:
            ValueError: No such level.
        """
        return await self._backend.set_talk(talk)

    async def start(self, game: str, *, params: Any = None) -> str:
        """Have her watch this game from now on. Safe to call again.

        Args:
            game: Its name, as the person knows it.
            params: A tool call's `params`: her hints then go to that
                conversation. Without them Core picks one.

        Returns:
            "" when she watches, else why not ("her eyes are off").
        """
        return await self._backend.start(game.strip(), params)

    async def stop(self) -> None:
        """Have her stop watching the game."""
        await self._backend.stop()

    async def moment(self, pictures: Sequence[tuple[bytes, float]]) -> bool:
        """Show her something that has just happened in the game.

        Silence is the usual answer: she decides whether it is worth a word,
        and is not even asked while she could not speak (somebody talks, she
        spoke a moment ago, quiet hours).

        Args:
            pictures: One to four of (JPEG, seconds ago), oldest first. The
                last one is best about 1920 wide: she reads numbers in it.

        Returns:
            True when she said something.
        """
        last = [(jpeg, max(0.0, float(age))) for jpeg, age in pictures][-MOST_PICTURES:]
        return bool(last) and await self._backend.moment(last)
