"""Tic-tac-toe with her, on a page in the app.

The table, the turns and what she hears come from `aiko.sdk.TableGame`; the
rules are in `board.py`. Her own model picks each of her moves, and the small
bot of `bot.py` moves only when her brain is out.
"""

from __future__ import annotations

import asyncio
import random
from pathlib import Path
from typing import Any

from pipecat.services.llm_service import FunctionCallParams

from aiko.sdk import PluginContext, Sensor, TableGame
from aiko.sdk.table import HER

from .board import DRAW, EMPTY, LINES, MARKS, Board, cell_name
from .bot import bot_cell

PAGE = Path(__file__).with_name("page.html")
TITLE = {
    "en": "Tic-tac-toe",
    "uk": "Хрестики-нулики",
    "ru": "Крестики-нолики",
    "es": "Tres en raya",
    "ja": "三目並べ",
}
# Spots on the page she may point at; the same names are in page.html (data-aiko).
PLACES = {
    "sit": {"en": "Sit down", "uk": "Сісти", "ru": "Сесть", "es": "Sentarse", "ja": "席に着く"},
    "start": {"en": "Start", "uk": "Почати", "ru": "Начать", "es": "Empezar", "ja": "開始"},
}


class TicTacToe(TableGame):
    name = "tic-tac-toe"
    min_seats = 2
    max_seats = 2
    # Everybody sees the whole board, so she says the idea behind her move aloud.
    open_information = True
    react_hint = (
        "React the way you would over a game of tic-tac-toe, in your own character, "
        "in one short line."
    )
    rules_hint = (
        "Tic-tac-toe on 3x3: three of your marks in a row, a column or a diagonal win. "
        "Cells are named by column and row: A1 is the top left, B2 the middle, C3 the bottom "
        "right. First finish a line of your own that lacks one mark; else take the cell that "
        "stops theirs; else make two lines at once."
    )

    def __init__(self, rng: random.Random | None = None, ctx: Any = None) -> None:
        super().__init__(rng, ctx)
        self.game: Board | None = None
        self.told_end = False
        # How many games were started at this table: who begins takes turns.
        self.games = 0

    # ---- the rules, as the table asks for them ------------------------------------

    def new_game(self, seats):
        ids = [s.id for s in seats]
        self.game = Board(ids if self.games % 2 == 0 else ids[::-1])
        self.games += 1
        self.told_end = False

    def waiting(self):
        return self.game.waiting() if self.game else []

    def legal(self, seat):
        cells = self.game.legal(seat) if self.game else []
        return {"place": [list(cell) for cell in cells]} if cells else {}

    def play(self, seat, move):
        if self.game is None:
            raise ValueError("no game")
        self.game.put(seat, move.get("cell"))

    def view(self, mine):
        g = self.game
        if g is None:
            return {}
        return {
            # Whose marks: sides[0] plays X, sides[1] plays O; cells hold 0, 1 or -1 (empty).
            "sides": list(g.seats),
            "board": [list(row) for row in g.cells],
            "turn": g.turn,
            "last": list(g.last) if g.last else None,
            "line": [list(cell) for cell in g.line],
            "over": g.over,
            # -1 while playing, -2 for a draw.
            "winner": g.winner,
        }

    def finished(self):
        return self.game is None or self.game.over

    def outcome(self):
        g = self.game
        if g is None or not g.over:
            return None
        if g.winner == DRAW:
            return dict.fromkeys(g.seats, "draw")
        return {s: "win" if i == g.winner else "loss" for i, s in enumerate(g.seats)}

    def bot_move(self, view, seat, legal):
        cell = bot_cell(view["board"], view["sides"].index(seat), self.rng)
        return {"action": "place", "cell": list(cell)} if cell else None

    # ---- what she reads and hears -------------------------------------------------

    def label(self, move):
        return cell_name(move["cell"])

    def describe(self, move):
        side = self.game.seats.index(HER) if self.game and HER in self.game.seats else 0
        return f"put your {MARKS[side]} on {cell_name(move['cell'])}"

    def position(self, view, seat):
        """The board as a player reads it: marks and lines, not row and column numbers."""
        me = view["sides"].index(seat)
        board = view["board"]

        def mark(r, c):
            return "-" if board[r][c] == EMPTY else MARKS[board[r][c]]

        rows = [f"{r + 1}  " + " ".join(mark(r, c) for c in range(3)) for r in range(3)]
        lines = [
            " ".join(cell_name(cell) for cell in line)
            + ": "
            + " ".join(mark(*cell) for cell in line)
            for line in LINES
        ]
        return "\n".join(
            [
                self.rules_hint,
                f"You play {MARKS[me]}, the other player {MARKS[1 - me]}; '-' is an empty cell.",
                "The board:",
                "   A B C",
                *rows,
                "Its eight lines:",
                *lines,
            ]
        )

    def situation(self, seat: str = HER) -> str:
        """The game in plain words for `seat`, whose own side is "I", never "you".

        She says these words to a person: from "you won" her model told the person
        that they had won, though the win was hers.
        """
        g = self.game
        if g is None or not self.on:
            return "No game of tic-tac-toe is going on."
        names = {s.id: s.name or s.id for s in self.table.seats}

        def who(i):
            return "I" if g.seats[i] == seat else names.get(g.seats[i], g.seats[i])

        parts = []
        for i in (0, 1):
            cells = [
                cell_name((r, c)) for r in range(3) for c in range(3) if g.cells[r][c] == i
            ]
            has = "have" if who(i) == "I" else "has"
            parts.append(f"{who(i)} ({MARKS[i]}) {has} {', '.join(cells) or 'nothing yet'}.")
        if g.winner == DRAW:
            parts.append("The game is over: a draw.")
        elif g.over:
            line = ", ".join(cell_name(cell) for cell in g.line)
            parts.append(f"The game is over: {who(g.winner)} won with {line}.")
        else:
            parts.append(f"Next to move: {who(g.turn)}.")
        return " ".join(p[0].upper() + p[1:] for p in parts)

    def tell(self, text, speak):
        # Each line carries the real board, so that she never makes the position up.
        home = text.startswith((f"At the {self.name} table", f"A game of {self.name} starts"))
        if home and self.game is not None and HER in self.game.seats:
            text = f"{text.rstrip('.')}. Now: {self.situation(HER)}"
        super().tell(text, speak)

    def news(self):
        g = self.game
        if g is None or not g.over or self.told_end:
            return [], False
        self.told_end = True
        if HER not in g.seats:
            return [], False
        if g.winner == DRAW:
            return ["The game is over: a draw."], True
        return [f"The game is over: I {'won' if g.seats[g.winner] == HER else 'lost'}."], True


class TableWatch(Sensor):
    """Only waits: with it she can be told about the game while a conversation runs."""

    name = "tic-tac-toe"

    async def run(self, ctx: PluginContext) -> None:
        await asyncio.Event().wait()


def register(ctx: PluginContext) -> None:
    """Called once when Aiko loads the plugin (the entry in plugin.toml)."""
    game = TicTacToe(ctx=ctx)

    async def tic_tac_toe_situation(params: FunctionCallParams):
        """How the tic-tac-toe game at the owner's table stands: the marks, whose move, who won.

        Call it when someone asks how the tic-tac-toe («крестики-нолики») game is going,
        whose move it is or who won; answer only from what it returns, where "I" is you, the
        companion, and the others go by their names. It makes no move:
        the person plays on the Tic-tac-toe page in the app.
        """
        await params.result_callback({"situation": game.situation()})

    ctx.add_sensor(TableWatch())
    ctx.add_tool(tic_tac_toe_situation)
    ctx.add_app(
        "tic_tac_toe", TITLE, PAGE.read_text("utf-8"), game.call, places=PLACES, guests=True
    )
