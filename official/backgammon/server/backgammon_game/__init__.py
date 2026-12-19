"""Nardy (long backgammon) with friends and companions.

One app, "Nardy", offered to friends (`guests=True`). The owner plays her,
or each person with the companion they brought is one side and teammates
roll in turn (`aiko.sdk.two_sides`, SDK 1.22). The table, her moves and a
friend's companion are `aiko.sdk.TableGame` (SDK 1.21); the rules are in
`nardy.py`, her play in `bot.py`.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, Sensor, TableGame, two_sides
from aiko.sdk.table import HER

from .bot import nardy_move, point_name
from .nardy import Nardy

PAGE = Path(__file__).with_name("board.html")
TITLE = {"en": "Nardy", "uk": "Нарди", "ru": "Нарды", "es": "Backgammon", "ja": "バックギャモン"}
PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти", "ru": "Сесть", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
}

_ctx: PluginContext | None = None


class NardyGame(TableGame):
    name = "nardy"
    min_seats = 2
    max_seats = 4
    react_hint = "React the way you would over a game of nardy, in your own character, in one short line."
    # For her own moves (SDK 1.24): she chooses, the bot only stands in.
    rules_hint = (
        "Long nardy (backgammon family). Your side is the index of your seat in 'sides'. "
        "board[point] = [owner side or -1, checkers]; a move takes one checker from point 'at' "
        "by one die to 'to' ('off' bears it off). One checker from the head per turn (except the "
        "first roll's doubles); you may not land on the other side's checkers. Bear off all 15 first to win."
    )

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.game: Nardy | None = None
        self.told_end = False

    def can_start(self, seats):
        if len(two_sides(seats)) != 2:
            return "nardy is two sides: two people, or you and your companion"
        return super().can_start(seats)

    def new_game(self, seats):
        self.game = Nardy(two_sides(seats), self.rng)
        self.told_end = False

    def waiting(self):
        return self.game.waiting() if self.game else []

    def legal(self, seat):
        return self.game.legal(seat) if self.game else {}

    def play(self, seat, move):
        assert self.game is not None
        self.game.act(seat, move)

    def view(self, mine):
        return self.game.view(mine) if self.game else {}

    def finished(self):
        return self.game is None or self.game.over

    def bot_move(self, view, seat, legal):
        return nardy_move(view, seat, legal, self.rng)

    def describe(self, move):
        if move.get("action") == "pass":
            return "could not move and passed"
        return f"moved a checker {move.get('die')} from {point_name(move.get("at", 0))}"

    def news(self):
        g = self.game
        if g is None or not g.over or self.told_end:
            return [], False
        self.told_end = True
        her_side = g.side_of(HER)
        if her_side < 0:
            return [], False
        won = g.winner == her_side
        mars = " with a «марс» (the other side bore off none)" if g.mars else ""
        return [f"The game is over: your side {'won' if won else 'lost'}{mars}."], True


GAME: NardyGame | None = None


def game() -> NardyGame:
    global GAME
    if GAME is None:
        GAME = NardyGame(ctx=_ctx)
    return GAME


async def _call(request: dict[str, Any]) -> dict:
    return await game().call(request)


class BoardWatch(Sensor):
    """Keeps the plugin able to tell her about the game while a conversation runs."""

    name = "nardy"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_sensor(BoardWatch())
    if PAGE.exists():
        ctx.add_app("nardy", TITLE, PAGE.read_text("utf-8"), _call, places=PLACES, guests=True)
