"""Dominoes plugin: the deal, who starts, matching ends, drawing and passing, the end, hidden hands, her play."""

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
            "dominoes_game", ROOT / "dominoes_game" / "__init__.py", submodule_search_locations=[str(ROOT / "dominoes_game")]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["dominoes_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


dm = _load()
rules = sys.modules["dominoes_game.rules"]
bot = sys.modules["dominoes_game.bot"]

OWNER = {"from": {"id": "owner", "name": "", "owner": True, "companion": {"name": "Aiko", "gender": "female", "body": True}}}
PASHA = {"from": {"id": "guest:a1", "name": "Pasha", "owner": False}}


def call(game, who, **request):
    return asyncio.run(game.call({**who, **request}))


def test_the_deal_and_the_boneyard():
    two = rules.Dominoes(["a", "b"], random.Random(1))
    assert [len(h) for h in two.hands.values()] == [7, 7] and len(two.boneyard) == 14
    four = rules.Dominoes(["a", "b", "c", "d"], random.Random(1))
    assert [len(h) for h in four.hands.values()] == [5] * 4 and len(four.boneyard) == 8
    every = sorted(t for h in four.hands.values() for t in h) + sorted(four.boneyard)
    assert sorted(every) == rules.FULL_SET


def test_the_lowest_double_starts_and_must_go_first():
    g = rules.Dominoes(["a", "b"], random.Random(0))
    g.hands = {"a": [(0, 0), (2, 5)], "b": [(3, 3), (1, 4)]}
    g._opening()
    assert g.seat == "b" and g.first == (3, 3)  # 1:1 first, 0:0 last
    assert g.legal("b") == {"place": [{"tile": [3, 3], "end": "right"}]}
    assert g.legal("a") == {}
    g.hands = {"a": [(2, 5), (0, 4)], "b": [(1, 6), (0, 3)]}
    g._opening()
    assert g.seat == "b" and g.first == (1, 6)  # no double: the heaviest tile


def test_tiles_match_the_ends_and_turn_to_fit():
    g = rules.Dominoes(["a", "b"], random.Random(0))
    g.hands = {"a": [(3, 3), (1, 3), (6, 6)], "b": [(3, 5), (0, 1)]}
    g.boneyard = [(6, 6)]
    g._opening()
    g.act("a", {"action": "place", "tile": [3, 3]})
    assert g.ends() == (3, 3)
    assert g.legal("b") == {"place": [{"tile": [3, 5], "end": "left"}]}  # same number both ends: once
    g.act("b", {"action": "place", "tile": [5, 3], "end": "left"})
    assert g.chain == [(5, 3), (3, 3)] and g.ends() == (5, 3) and g.origin == 1
    g.act("a", {"action": "place", "tile": [1, 3], "end": "right"})
    assert g.chain[-1] == (3, 1) and g.ends() == (5, 1)
    with pytest.raises(ValueError):
        g.act("b", {"action": "place", "tile": [0, 1], "end": "left"})
    g.act("b", {"action": "place", "tile": [0, 1], "end": "right"})
    assert g.over and g.winners == ["b"] and g.how == "out"
    assert g.points() == 12  # the 6:6 left in a's hand


def test_drawing_then_passing_then_blocked():
    g = rules.Dominoes(["a", "b"], random.Random(0))
    g.hands = {"a": [(6, 6), (0, 0)], "b": [(1, 2), (2, 2), (4, 4)]}
    g.boneyard = [(0, 5)]
    g._opening()  # 2:2 is the lowest double
    g.act("b", {"action": "place", "tile": [2, 2]})
    assert g.legal("a") == {"draw": True}
    g.act("a", {"action": "draw"})
    assert g.seat == "a" and (0, 5) in g.hands["a"]
    assert g.legal("a") == {"pass": True}
    g.act("a", {"action": "pass"})
    g.act("b", {"action": "place", "tile": [1, 2], "end": "left"})
    assert g.legal("a") == {"pass": True}
    g.act("a", {"action": "pass"})
    g.act("b", {"action": "pass"})
    assert g.over and g.how == "blocked" and g.winners == ["b"]  # 8 pips against 17


def test_hidden_hands_until_the_end():
    game = dm.DominoesGame(random.Random(3))
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    call(game, PASHA, op="sit", name="Pasha")
    s = call(game, OWNER, op="start")
    assert set(s["view"]["hands"]) == {"owner"}
    assert s["view"]["counts"] == {"owner": 5, "her": 5, "guest:a1": 5}
    assert set(call(game, PASHA, op="state")["view"]["hands"]) == {"guest:a1"}


@pytest.mark.parametrize("seed", range(6))
def test_a_whole_round_with_her_and_a_friend(seed):
    game = dm.DominoesGame(random.Random(seed))
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    call(game, PASHA, op="sit", name="Pasha")
    s = call(game, OWNER, op="start")
    rng = random.Random(seed)
    for _ in range(200):
        if not s["playing"]:
            break
        for who, seat in ((OWNER, "owner"), (PASHA, "guest:a1")):
            st = call(game, who, op="state")
            legal = st["legal"].get(seat)
            if legal:
                move = bot.dominoes_move(st["view"], seat, legal, rng) if seat == "owner" else (
                    {"action": "place", **rng.choice(legal["place"])} if "place" in legal else {"action": next(iter(legal))}
                )
                s = call(game, who, op="act", seat=seat, **move)
                assert "error" not in s, s.get("error")
        s = call(game, OWNER, op="state")
    assert not s["playing"] and s["view"]["over"]
    v = s["view"]
    assert set(v["hands"]) == {"owner", "her", "guest:a1"}  # all shown at the end
    assert sum(v["scores"].values()) == v["points"]


def test_her_play_beats_random_moves():
    wins = 0
    for seed in range(40):
        rng = random.Random(seed)
        g = rules.Dominoes(["me", "her"], rng)
        while not g.over:
            seat = g.seat
            legal = g.legal(seat)
            if seat == "her":
                move = bot.dominoes_move(g.view({"her"}), seat, legal, rng)
            elif "place" in legal:
                move = {"action": "place", **rng.choice(legal["place"])}
            else:
                move = {"action": next(iter(legal))}
            g.act(seat, move)
        wins += g.winners == ["her"]
    assert wins >= 22


def test_five_players_cannot_start():
    game = dm.DominoesGame(random.Random(1))
    call(game, OWNER, op="sit", companion=True)
    call(game, PASHA, op="sit", companion={"name": "Roxy", "gender": "female", "body": True})
    s = call(game, {"from": {"id": "guest:b2", "name": "Ira", "owner": False}}, op="sit")
    assert "error" in s or len(s["seats"]) <= 4


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself, case D170.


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
        game = dm.DominoesGame(random.Random(5), brain)
        await game.call({**OWNER, "op": "sit", "name": "Nazar", "companion": True})
        await game.call({**OWNER, "op": "start"})
        for _ in range(60):
            await game.settled()
            state = await game.call({**OWNER, "op": "state"})
            assert state["engine_moved"] is False
            if not game.playing:
                break
            seat = next(s for s in state["waiting"] if s != "her")
            move = game.bot_move(game.view({seat}), seat, game.legal(seat))
            await game.call({**OWNER, "op": "act", "seat": seat, **move})
        await game.settled()
        assert brain.asked >= 3 and game.engine_moved is False

    asyncio.run(go())


def test_every_move_the_engine_could_make_for_her_is_offered_to_her():
    async def go():
        game = dm.DominoesGame(random.Random(6))
        await game.call({**OWNER, "op": "sit", "name": "Nazar", "companion": True})
        await game.call({**OWNER, "op": "start"})
        for _ in range(60):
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
