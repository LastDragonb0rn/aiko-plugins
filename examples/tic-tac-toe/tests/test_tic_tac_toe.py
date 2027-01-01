"""Tests run with the public SDK only: `pip install aiko-sdk pytest`, then `pytest`."""

import asyncio
import random
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

# The plugin's code lives in server/, the way Aiko loads it.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

import tic_tac_toe as plugin  # noqa: E402
from aiko.sdk import PluginContext  # noqa: E402
from tic_tac_toe.board import DRAW, Board  # noqa: E402
from tic_tac_toe.bot import bot_cell  # noqa: E402

ME = {"from": {"id": "owner", "owner": True, "companion": {"name": "Aiko", "gender": "female"}}}
FRIEND = {"from": {"id": "guest:1", "name": "Sam", "owner": False}}


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Never the real ~/.aiko."""
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))


class Brain:
    """Stands in for Core: her model takes the first or the last move it is offered."""

    def __init__(self, pick=-1):
        self.pick, self.asked, self.told, self.results = pick, [], [], []

    async def choose_move(self, game, position, moves, *, plan="", difficulty=""):
        self.asked.append((position, moves, plan))
        return {"move": moves[self.pick], "plan": f"hold {moves[self.pick]}"}

    async def publish(self, text, **how):
        self.told.append((text, how["requires_reply"]))

    async def record_game(self, game, players):
        self.results.append({p["role"]: p["outcome"] for p in players})

    async def game_score(self, game):
        return {"owner": 0, "her": len(self.results), "draws": 0}


async def seated(ctx=None):
    game = plugin.TicTacToe(random.Random(1), ctx)
    await game.call({"op": "sit", "name": "Kim", "companion": True, **ME})
    state = await game.call({"op": "start", **ME})
    return game, state


async def act(game, cell, who=ME, seat="owner"):
    state = await game.call({"op": "act", "seat": seat, "action": "place", "cell": cell, **who})
    await game.settled()
    return state


# ---- the rules ------------------------------------------------------------------


@pytest.mark.parametrize(
    "moves, winner",
    [
        ([(0, 0), (1, 0), (0, 1), (1, 1), (0, 2)], 0),  # a row
        ([(0, 0), (0, 1), (0, 2), (1, 1), (2, 0), (2, 1)], 1),  # a column, by O
        ([(0, 2), (0, 0), (1, 1), (0, 1), (2, 0)], 0),  # a diagonal
        ([(0, 0), (1, 1), (2, 2), (0, 1), (2, 1), (2, 0), (0, 2), (1, 2), (1, 0)], DRAW),
    ],
)
def test_how_a_game_ends(moves, winner):
    board = Board(["a", "b"])
    for i, cell in enumerate(moves):
        assert not board.over
        board.put("ab"[i % 2], cell)
    assert board.winner == winner and board.waiting() == []
    assert len(board.line) == (0 if winner == DRAW else 3)


@pytest.mark.parametrize("cell", [None, [0], [0, 3], [-1, 0], ["0", 0], [True, 0], [1, 1]])
def test_a_wrong_cell_is_refused(cell):
    board = Board(["a", "b"])
    board.put("a", (1, 1))
    with pytest.raises(ValueError):
        board.put("b", cell)
    with pytest.raises(ValueError):
        board.put("a", (0, 0))
    assert sum(row.count(-1) for row in board.cells) == 8


def test_the_stand_in_wins_then_blocks():
    rng = random.Random(0)
    assert bot_cell([[1, 1, -1], [0, 0, -1], [-1, -1, -1]], 1, rng) == (0, 2)
    assert bot_cell([[1, -1, -1], [0, 0, -1], [-1, -1, -1]], 1, rng) == (1, 2)


# ---- the table ------------------------------------------------------------------


def test_a_whole_game_with_the_stand_in():
    async def go():
        game, state = await seated()
        while state["playing"]:
            state = await act(game, state["legal"]["owner"]["place"][0])
            assert "error" not in state
        assert state["view"]["over"] and state["waiting"] == [] and state["engine_moved"]

    asyncio.run(go())


def test_she_chooses_every_move_and_hears_about_the_game():
    async def go():
        brain = Brain()
        game, _ = await seated(brain)
        for cell in ([0, 0], [0, 1]):
            state = await act(game, cell)
            assert state["waiting"] == ["her"]  # the page is not kept waiting
            assert not game.engine_moved
        # She took the last cell offered each time, C3 and then B3.
        assert [moves[-1] for _, moves, _ in brain.asked] == ["C3", "B3"]
        position, moves, plan = brain.asked[1]
        assert moves == ["C1", "A2", "B2", "C2", "A3", "B3"] and plan == "hold C3"
        assert "1  X X -" in position and "You play O" in position
        spoken = [text for text, reply in brain.told if reply]
        assert "You put your O on C3. Your plan, as you chose: hold C3. Now: " in spoken[1]
        assert "Kim (X) has A1. I (O) have C3. Next to move: Kim." in spoken[1]
        await act(game, [0, 2])
        assert "The game is over: I lost." in brain.told[-1][0] and brain.told[-1][1]
        assert brain.results == [{"owner": "win", "her": "loss"}]
        # The next game: she begins.
        await game.call({"op": "start", **ME})
        await game.settled()
        assert game.game.seats == ["her", "owner"] and game.game.cells[2][2] == 0

    asyncio.run(go())


def test_who_won_is_never_said_as_you():
    """Asked who won, she read "you won" as the person's win and said so (R37)."""

    async def go():
        brain = Brain(pick=0)
        game, _ = await seated(brain)
        # She takes the first free cell each time: A1, B1 and C1.
        for cell in ([2, 0], [2, 1], [1, 2]):
            await act(game, cell)
        assert brain.results == [{"owner": "loss", "her": "win"}]
        said = game.situation()
        assert said.endswith("The game is over: I won with A1, B1, C1.")
        assert "you" not in said.lower().split()
        assert "The game is over: I won." in brain.told[-1][0]

    asyncio.run(go())


def test_the_page_scrolls_in_the_colours_of_the_theme():
    assert "scrollbar-color: var(--line" in plugin.PAGE.read_text("utf-8")


def test_a_wrong_move_gives_an_error_and_changes_nothing():
    async def go():
        game, _ = await seated()
        before = await act(game, [1, 1])
        for cell, words in (([1, 1], "taken"), ([5, 5], "no such cell"), (None, "no such cell")):
            after = await act(game, cell)
            assert words in after["error"]
            assert after["view"] == before["view"] and after["version"] == before["version"]
        assert "not your seat" in (await act(game, [0, 1], seat="her"))["error"]
        assert "not your seat" in (await act(game, [0, 1], who=FRIEND))["error"]

    asyncio.run(go())


def test_every_free_cell_is_offered_to_her():
    async def go():
        game, _ = await seated()
        legal = {"place": [[r, c] for r in range(3) for c in range(3)]}
        names = [game.label(m) for m in game.options("her", legal)]
        assert names == ["A1", "B1", "C1", "A2", "B2", "C2", "A3", "B3", "C3"]

    asyncio.run(go())


def test_a_friend_can_sit_down_in_her_place():
    async def go():
        game = plugin.TicTacToe()
        await game.call({"op": "sit", "companion": False, **ME})
        await game.call({"op": "sit", **FRIEND})
        await game.call({"op": "start", **ME})
        await act(game, [0, 0])
        state = await act(game, [1, 1], who=FRIEND, seat="guest:1")
        assert "error" not in state and state["waiting"] == ["owner"]
        assert not state["can_end"]

    asyncio.run(go())


# ---- what Aiko loads ------------------------------------------------------------


def ask(tool):
    answers = []

    async def result_callback(result):
        answers.append(result)

    asyncio.run(tool(SimpleNamespace(result_callback=result_callback)))
    return answers[0]["situation"]


def test_the_page_and_the_tool_share_one_game(tmp_path):
    ctx = PluginContext(plugin_id="tic-tac-toe", config=None)
    plugin.register(ctx)
    app, tool = ctx.apps["tic_tac_toe"], ctx.tools[0]
    assert app.guests and len(ctx.sensors) == 1
    for place in app.places:
        assert f'data-aiko="{place}"' in app.page
    assert ask(tool) == "No game of tic-tac-toe is going on."

    async def go():
        await app.call({"op": "sit", "name": "Kim", "companion": True, **ME})
        await app.call({"op": "start", **ME})
        await app.call({"op": "act", "seat": "owner", "cell": [0, 0], **ME})
        await app.call.__self__.settled()
        # Without Core her brain is out: the bot moved, and the page is told so.
        state = await app.call({"op": "state", **ME})
        assert state["engine_moved"] and state["waiting"] == ["owner"]

    asyncio.run(go())
    assert "Kim (X) has A1. I (O) have B2." in ask(tool)
    assert str(ctx.data_dir).startswith(str(tmp_path))

    # Core starts again: the same game goes on.
    again = PluginContext(plugin_id="tic-tac-toe", config=None)
    plugin.register(again)
    state = asyncio.run(again.apps["tic_tac_toe"].call({"op": "state", **ME}))
    assert state["playing"] and state["view"]["board"][1][1] == 1
