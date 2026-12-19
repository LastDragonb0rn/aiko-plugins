"""Reversi with friends and companions.

One app, "Reversi", offered to friends (`guests=True`). The owner plays
her, or each person with the companion they brought is one side and
teammates take the side's moves in turn (`aiko.sdk.two_sides`, SDK 1.22).
The table, her moves and a friend's companion are `aiko.sdk.TableGame`
(SDK 1.21); the rules are in `board.py`, her play in `bot.py`.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, Sensor, TableGame, two_sides
from aiko.sdk.table import HER

from .board import Reversi
from .bot import cell_name, reversi_move

PAGE = Path(__file__).with_name("board.html")
TITLE = {"en": "Reversi", "uk": "Реверсі", "ru": "Реверси", "es": "Reversi", "ja": "リバーシ"}
PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти", "ru": "Сесть", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
}

_ctx: PluginContext | None = None


class ReversiGame(TableGame):
    name = "reversi"
    min_seats = 2
    max_seats = 4
    react_hint = "React the way you would over a game of reversi, in your own character, in one short line."
    # For her own moves (SDK 1.24): she chooses, the bot only stands in.
    rules_hint = (
        "Reversi (Othello) on 8x8. board[row][col] holds the side number (0 or 1, the index in "
        "'sides') or -1 for empty; cells are [row, col] from 0. A disc must outflank the other "
        "side's discs in a line, which turn to yours; corners and edges are strong. Most discs at the end wins."
    )

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.game: Reversi | None = None
        self.told_end = False

    def can_start(self, seats):
        if len(two_sides(seats)) != 2:
            return "reversi is two sides: two people, or you and your companion"
        return super().can_start(seats)

    def new_game(self, seats):
        self.game = Reversi(two_sides(seats))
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
        return reversi_move(view, seat, legal, self.rng)

    def describe(self, move):
        turned = len(self.game.last.get("turned", [])) if self.game else 0
        return f"put a disc on {cell_name(move.get('cell', [0, 0]))} and turned {turned}"

    def news(self):
        g = self.game
        if g is None or not g.over or self.told_end:
            return [], False
        self.told_end = True
        her_side = g.side_of(HER)
        if her_side < 0:
            return [], False
        dark, light = g.view(set())["counts"]
        score = f"{dark}:{light}"
        if g.winner == -2:
            return [f"The game is over: a draw, {score}."], True
        return [f"The game is over ({score}): your side {'won' if g.winner == her_side else 'lost'}."], True


GAME: ReversiGame | None = None


def game() -> ReversiGame:
    global GAME
    if GAME is None:
        GAME = ReversiGame(ctx=_ctx)
    return GAME


async def _call(request: dict[str, Any]) -> dict:
    return await game().call(request)


class BoardWatch(Sensor):
    """Keeps the plugin able to tell her about the game while a conversation runs."""

    name = "reversi"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_sensor(BoardWatch())
    if PAGE.exists():
        ctx.add_app("reversi", TITLE, PAGE.read_text("utf-8"), _call, places=PLACES, guests=True)
