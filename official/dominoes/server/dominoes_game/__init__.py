"""Dominoes with friends and companions.

One app, "Dominoes", offered to friends (`guests=True`). Two to four
players, each for themself: the owner, her, a friend and the friend's
companion, each with their own hidden hand. The table, her moves and a
friend's companion are `aiko.sdk.TableGame` (SDK 1.21); the rules are in
`rules.py`, her play in `bot.py`. The table keeps everyone's points across
rounds until they get up.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

from aiko.sdk import PluginContext, Sensor, TableGame
from aiko.sdk.table import HER

from .bot import dominoes_move, tile_name
from .rules import Dominoes

PAGE = Path(__file__).with_name("table.html")
TITLE = {"en": "Dominoes", "uk": "Доміно", "ru": "Домино", "es": "Dominó", "ja": "ドミノ"}
PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти", "ru": "Сесть", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
}

_ctx: PluginContext | None = None


class DominoesGame(TableGame):
    name = "dominoes"
    min_seats = 2
    max_seats = 4
    react_hint = "React the way you would over a game of dominoes, in your own character, in one short line."
    # For her own moves (SDK 1.24): she chooses, the bot only stands in.
    rules_hint = (
        "Dominoes, block/draw game. 'hands' shows only your own tiles; 'chain' is the line of play "
        "and 'ends' the open numbers. Put a tile whose number matches an end on that end, draw from "
        "the boneyard when you cannot, pass when it is empty. Empty your hand first; heavy tiles count against you."
    )

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.game: Dominoes | None = None
        self.told_end = False
        self.scores: dict[str, int] = {}

    def new_game(self, seats):
        ids = [s.id for s in seats]
        self.scores = {i: self.scores.get(i, 0) for i in ids}
        self.game = Dominoes(ids, self.rng)
        self.told_end = False

    def waiting(self):
        return self.game.waiting() if self.game else []

    def legal(self, seat):
        return self.game.legal(seat) if self.game else {}

    def play(self, seat, move):
        assert self.game is not None
        self.game.act(seat, move)
        if self.game.over and len(self.game.winners) == 1:
            winner = self.game.winners[0]
            self.scores[winner] = self.scores.get(winner, 0) + self.game.points()

    def view(self, mine):
        if not self.game:
            return {}
        return {**self.game.view(mine), "scores": dict(self.scores)}

    def finished(self):
        return self.game is None or self.game.over

    def bot_move(self, view, seat, legal):
        return dominoes_move(view, seat, legal, self.rng)

    def describe(self, move):
        action = move.get("action")
        if action == "place":
            return f"put down {tile_name(move.get('tile', [0, 0]))}"
        return "drew from the boneyard" if action == "draw" else "passed"

    def news(self):
        g = self.game
        if g is None or not g.over or self.told_end:
            return [], False
        self.told_end = True
        if HER not in g.seats:
            return [], False
        names = {s.id: s.name for s in self.table.seats}
        how = "went out" if g.how == "out" else "had the fewest pips when nobody could move"
        if HER in g.winners and len(g.winners) == 1:
            return [f"The round is over: you {how} and won {g.points()} points."], True
        if HER in g.winners:
            return ["The round is over: nobody could move and you shared the fewest pips."], True
        who = ", ".join(names.get(w, w) for w in g.winners)
        return [f"The round is over: {who} {how}; you had {sum(a + b for a, b in g.hands[HER])} pips left."], True


GAME: DominoesGame | None = None


def game() -> DominoesGame:
    global GAME
    if GAME is None:
        GAME = DominoesGame(ctx=_ctx)
    return GAME


async def _call(request: dict[str, Any]) -> dict:
    return await game().call(request)


class TableWatch(Sensor):
    """Keeps the plugin able to tell her about the game while a conversation runs."""

    name = "dominoes"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


def register(ctx: PluginContext) -> None:
    """Entry point named in plugin.toml."""
    global _ctx
    _ctx = ctx
    ctx.add_sensor(TableWatch())
    if PAGE.exists():
        ctx.add_app("dominoes", TITLE, PAGE.read_text("utf-8"), _call, places=PLACES, guests=True)
