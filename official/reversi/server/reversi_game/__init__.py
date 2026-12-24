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

from pipecat.services.llm_service import FunctionCallParams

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
COLOURS = ("dark", "light")


def side_names(table, sides: list[list[str]], seat: str) -> tuple[int, list[str], list[str]]:
    """`seat`'s side (-1 when it does not play), how each side is named to it, and who plays it.

    "your side" for its own, the other side by the names on it; the second
    list is each side's players as `seat` says them ("you and Aiko").
    """
    names = {s.id: s.name or "the owner" for s in table.seats}
    mine = next((i for i, m in enumerate(sides) if seat in m), -1)
    labels, players = [], []
    for i, members in enumerate(sides):
        said = ["you" for x in members if x == seat] + [names.get(x, x) for x in members if x != seat]
        players.append(" and ".join(said))
        labels.append("your side" if i == mine else " and ".join(said) + "'s side")
    return mine, labels, players


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def plural(n: int, word: str) -> str:
    return f"{n} {word}" + ("" if n == 1 else "s")


class ReversiGame(TableGame):
    # Everyone sees the whole board: her plan is hers to say with her move (aisuka D220).
    open_information = True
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
        return reversi_move(view, seat, legal, self.rng)

    def label(self, move):
        # The board's own names, as in what she hears after the move: the
        # options were 0-based cells and her plan was off by one (aisuka D222).
        return f"disc on {cell_name(move.get('cell', [0, 0]))}"

    def describe(self, move):
        turned = len(self.game.last.get("turned", [])) if self.game else 0
        return f"put a disc on {cell_name(move.get('cell', [0, 0]))} and turned {turned}"

    def situation(self, seat: str = HER) -> str:
        """The game in plain words for `seat`: what she answers "how am I doing?" from."""
        g = self.game
        if g is None or not self.on:
            return "No game of reversi is going on."
        side, labels, players = side_names(self.table, g.sides, seat)
        discs = g.view(set())["counts"]
        empty = 64 - sum(discs)
        parts = [
            f"{cap(labels[i])} ({COLOURS[i]}" + (f", {players[i]}" if i == side and players[i] != "you" else "")
            + f"): {plural(discs[i], 'disc')}."
            for i in (0, 1)
        ]
        parts.append(f"{plural(empty, 'cell')} empty.")
        first = max(side, 0)
        gap = discs[first] - discs[1 - first]
        if g.over:
            if g.winner == -2:
                parts.append(f"The game is over: a draw, {discs[0]}:{discs[1]}.")
            else:
                parts.append(f"The game is over: {labels[g.winner]} won, {discs[g.winner]}:{discs[1 - g.winner]}.")
        else:
            if gap == 0:
                parts.append("The discs are even.")
            else:
                ahead = first if gap > 0 else 1 - first
                parts.append(f"{cap(labels[ahead])} leads by {plural(abs(gap), 'disc')}.")
            parts.append("Discs turn over fast in reversi: a lead now can flip by the end.")
            mover = g.player()
            names = {s.id: s.name for s in self.table.seats}
            parts.append(f"Next to move: {'you' if mover == seat else names.get(mover, mover)}.")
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


async def reversi_situation(params: FunctionCallParams):
    """How the reversi game at the owner's table stands: discs on each side, who leads, whose move.

    Call it whenever someone asks how the game is going, what the score is,
    or who is winning; answer only from what it returns.
    """
    await params.result_callback({"situation": game().situation(HER)})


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
    ctx.add_tool(reversi_situation)
    if PAGE.exists():
        ctx.add_app("reversi", TITLE, PAGE.read_text("utf-8"), _call, places=PLACES, guests=True)
