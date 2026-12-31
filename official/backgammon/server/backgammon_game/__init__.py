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

from pipecat.services.llm_service import FunctionCallParams

from aiko.sdk import PluginContext, Sensor, TableGame, two_sides
from aiko.sdk.table import HER

from .bot import nardy_move, point_name
from .nardy import CHECKERS, HOME, Nardy

PAGE = Path(__file__).with_name("board.html")
TITLE = {"en": "Nardy", "uk": "Нарди", "ru": "Нарды", "es": "Backgammon", "ja": "バックギャモン"}
PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти", "ru": "Сесть", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
}

_ctx: PluginContext | None = None


def side_names(table, sides: list[list[str]], seat: str) -> tuple[int, list[str], list[str]]:
    """`seat`'s side (-1 when it does not play), how each side is named to it, and who plays it.

    Her own side in the first person ("my side", "I and Aiko"), the other side by the
    names on it, never "you"/"your side": speaking to the person, the model read "your"
    as the person's and so swapped the counts (aisuka D180, BG17).
    """
    names = {s.id: s.name or "the owner" for s in table.seats}
    mine = next((i for i, m in enumerate(sides) if seat in m), -1)
    labels, players = [], []
    for i, members in enumerate(sides):
        said = ["I" for x in members if x == seat] + [names.get(x, x) for x in members if x != seat]
        players.append(" and ".join(said))
        labels.append("my side" if i == mine else " and ".join(said) + "'s side")
    return mine, labels, players


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


class NardyGame(TableGame):
    # Everyone sees the whole board: her plan is hers to say with her move (aisuka D220).
    open_information = True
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

    def outcome(self):
        """Who won, per seat, for the players' ratings (SDK 1.25)."""
        g = self.game
        if g is None or not g.over:
            return None
        out = {}
        for s in self.table.seats:
            side = g.side_of(s.id)
            if side < 0:
                continue
            out[s.id] = "draw" if g.winner == -2 else "win" if g.winner == side else "loss"
        return out

    def bot_move(self, view, seat, legal):
        return nardy_move(view, seat, legal, self.rng)

    def label(self, move):
        # The board's own point numbers, as in what she hears after the move:
        # the options were 0-based and her plan was off by one (aisuka D222).
        if move.get("action") == "pass":
            return "pass"
        return f"checker {move.get('die')} from {point_name(move.get('at', 0))}"

    def describe(self, move):
        if move.get("action") == "pass":
            return "could not move and passed"
        return f"moved a checker {move.get('die')} from {point_name(move.get("at", 0))}"

    def situation(self, seat: str = HER) -> str:
        """The game in plain words for `seat`: what she answers "how am I doing?" from."""
        g = self.game
        if g is None or not self.on:
            return "No game of nardy is going on."
        side, labels, players = side_names(self.table, g.sides, seat)
        pips = g.view(set())["pips"]
        parts = []
        for i in (0, 1):
            home = sum(g.pos.checkers[i][HOME:])
            who = f" ({players[i]})" if i == side and players[i] != "I" else ""
            parts.append(
                f"{cap(labels[i])}{who}: {g.pos.off[i]} of {CHECKERS} checkers borne off, "
                f"{home} more in the home, {plural(pips[i], 'pip')} left to go."
            )
        if g.over:
            mars = " with a «марс» (the other side bore off none)" if g.mars else ""
            parts.append(f"The game is over: {labels[g.winner]} won{mars}.")
        else:
            first = max(side, 0)
            gap = pips[1 - first] - pips[first]
            if gap == 0:
                parts.append("The race is even.")
            else:
                ahead = first if gap > 0 else 1 - first
                parts.append(f"{cap(labels[ahead])} is ahead in the race by {plural(abs(gap), 'pip')}.")
            names = {s.id: s.name for s in self.table.seats}
            mover = g.player()
            dice = "-".join(str(d) for d in g.rolled)
            parts.append(f"Next to move: {'I' if mover == seat else names.get(mover, mover)}, with {dice} rolled.")
        return " ".join(parts)

    def tell(self, text: str, speak: bool) -> None:
        # Every line she hears about this table carries where it stands, so she never guesses the score.
        home = text.startswith((f"At the {self.name} table", f"A game of {self.name} starts"))
        if home and self.game is not None and HER in self.table.ids():
            text = f"{text} Now: {self.situation(HER)}"
        super().tell(text, speak)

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
        return [f"The game is over: my side {'won' if won else 'lost'}{mars}."], True


GAME: NardyGame | None = None


def game() -> NardyGame:
    global GAME
    if GAME is None:
        GAME = NardyGame(ctx=_ctx)
    return GAME


async def _call(request: dict[str, Any]) -> dict:
    return await game().call(request)


async def nardy_situation(params: FunctionCallParams):
    """How the nardy game at the owner's table stands: checkers off and pips left on each side, who leads, whose roll.

    Call it whenever someone asks how the game is going, how many checkers
    are off, or who is winning; answer only from what it returns.
    """
    await params.result_callback({"situation": game().situation(HER)})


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
    ctx.add_tool(nardy_situation)
    if PAGE.exists():
        ctx.add_app("nardy", TITLE, PAGE.read_text("utf-8"), _call, places=PLACES, guests=True)
