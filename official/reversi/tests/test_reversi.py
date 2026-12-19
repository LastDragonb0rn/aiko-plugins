"""Reversi plugin: outflanking, passing, the end, sides, her play."""

import asyncio
import importlib.util
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "server"


def _load():
    sys.path.insert(0, str(ROOT))
    try:
        spec = importlib.util.spec_from_file_location(
            "reversi_game", ROOT / "reversi_game" / "__init__.py", submodule_search_locations=[str(ROOT / "reversi_game")]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["reversi_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


rv = _load()
bd = sys.modules["reversi_game.board"]
bot = sys.modules["reversi_game.bot"]

OWNER = {"from": {"id": "owner", "name": "", "owner": True, "companion": {"name": "Aiko", "gender": "female", "body": True}}}
PASHA = {"from": {"id": "guest:a1", "name": "Pasha", "owner": False}}


def call(game, who, **request):
    return asyncio.run(game.call({**who, **request}))


def test_the_opening_has_four_moves_and_a_move_turns_the_line():
    b = bd.start()
    assert sorted(bd.moves(b, 0)) == [(2, 3), (3, 2), (4, 5), (5, 4)]
    assert bd.flips(b, 0, 2, 3) == [(3, 3)]
    assert bd.flips(b, 0, 0, 0) == []


def test_a_side_with_no_move_passes_and_the_game_ends_when_neither_can():
    g = bd.Reversi([["a"], ["b"]])
    g.board = [[bd.EMPTY] * 8 for _ in range(8)]
    g.board[0][0], g.board[0][1] = 0, 1
    g.board[7][7] = 1
    g.act("a", {"cell": [0, 2]})
    # Light has no move now, nor dark: the game is over, dark 3 against light 1.
    assert g.over and g.winner == 0


def test_illegal_cells_are_refused():
    g = bd.Reversi([["a"], ["b"]])
    with pytest.raises(ValueError):
        g.act("a", {"cell": [0, 0]})
    with pytest.raises(ValueError):
        g.act("b", {"cell": [2, 3]})


@pytest.mark.parametrize("seed", range(4))
def test_owner_against_her_to_the_end(seed):
    game = rv.ReversiGame(random.Random(seed))
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    s = call(game, OWNER, op="start")
    rng = random.Random(seed)
    for _ in range(100):
        if not s["playing"]:
            break
        cells = s["legal"]["owner"]["place"]
        s = call(game, OWNER, op="act", seat="owner", action="place", cell=rng.choice(cells))
        assert "error" not in s, s.get("error")
    assert not s["playing"]
    assert sum(s["view"]["counts"]) <= 64 and s["view"]["winner"] in (0, 1, -2)


def test_her_play_beats_random_moves():
    wins = 0
    for seed in range(10):
        g = bd.Reversi([["me"], ["her"]])
        rng = random.Random(seed)
        while not g.over:
            seat = g.player()
            legal = g.legal(seat)
            if seat == "her":
                g.act(seat, bot.reversi_move(g.view({"her"}), seat, legal, rng))
            else:
                g.act(seat, {"cell": rng.choice(legal["place"])})
        wins += g.winner == 1
    assert wins >= 8


def test_a_friend_and_three_people():
    game = rv.ReversiGame(random.Random(1))
    call(game, OWNER, op="sit")
    call(game, PASHA, op="sit")
    call(game, {"from": {"id": "guest:b2", "name": "Ira", "owner": False}}, op="sit")
    assert "two sides" in call(game, OWNER, op="start")["error"]


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself, case D169.


class _Brain:
    """Her brain: picks any offered move (a real one thinks; the test checks the wiring)."""

    def __init__(self, rng):
        self.rng = rng
        self.asked = 0

    async def choose_move(self, game, position, moves, *, plan="", difficulty=""):
        self.asked += 1
        assert moves and len(set(moves)) == len(moves) and "'her'" in position
        return {"move": self.rng.choice(moves), "plan": "keep going"}

    async def publish(self, text, **kw):
        pass


def test_she_chooses_her_moves_herself_and_the_engine_never_steps_in():
    async def go():
        brain = _Brain(random.Random(5))
        game = rv.ReversiGame(random.Random(5), brain)
        await game.call({**OWNER, "op": "sit", "name": "Nazar", "companion": True})
        await game.call({**OWNER, "op": "start"})
        for _ in range(80):
            await game.settled()
            state = await game.call({**OWNER, "op": "state"})
            assert state["engine_moved"] is False
            if not game.playing:
                break
            seat = next(s for s in state["waiting"] if s != "her")
            move = game.bot_move(game.view({seat}), seat, game.legal(seat))
            await game.call({**OWNER, "op": "act", "seat": seat, **move})
        await game.settled()
        assert brain.asked >= 5 and game.engine_moved is False

    asyncio.run(go())


def test_every_move_the_engine_could_make_for_her_is_offered_to_her():
    async def go():
        game = rv.ReversiGame(random.Random(6))
        await game.call({**OWNER, "op": "sit", "name": "Nazar", "companion": True})
        await game.call({**OWNER, "op": "start"})
        for _ in range(80):
            if not game.playing:
                break
            for seat in list(game.waiting()):
                legal = game.legal(seat)
                if not legal:
                    continue
                offered = game.options(seat, legal)
                move = game.bot_move(game.view({seat}), seat, legal)
                key = lambda m: {k: v for k, v in m.items() if k != "amount" or m.get("action") == "raise"}
                assert any(key(move).items() <= o.items() or key(o).items() <= move.items() for o in offered), (
                    move,
                    offered,
                )
                await game.call({**OWNER, "op": "act", "seat": seat, **move}) if seat != "her" else None
                break
            else:
                break

    asyncio.run(go())
