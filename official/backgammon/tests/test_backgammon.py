"""Nardy plugin: long nardy rules, dice, the head, no hitting, primes, bearing off, her play."""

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
            "backgammon_game", ROOT / "backgammon_game" / "__init__.py", submodule_search_locations=[str(ROOT / "backgammon_game")]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["backgammon_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


bg = _load()
nd = sys.modules["backgammon_game.nardy"]
bot = sys.modules["backgammon_game.bot"]

OWNER = {"from": {"id": "owner", "name": "", "owner": True, "companion": {"name": "Aiko", "gender": "female", "body": True}}}
PASHA = {"from": {"id": "guest:a1", "name": "Pasha", "owner": False}}


def call(game, who, **request):
    return asyncio.run(game.call({**who, **request}))


def empty() -> "nd.Position":
    return nd.Position([[0] * 24, [0] * 24], [0, 0])


def test_the_heads_face_each_other():
    assert nd.board_point(0, 0) == 0 and nd.board_point(1, 0) == 12
    assert nd.track_of(1, 11) == 23
    pos = nd.Position()
    assert pos.owner(0) == 0 and pos.owner(12) == 1


def test_one_checker_leaves_the_head_and_a_big_double_first_takes_two():
    pos = nd.Position()
    plans = nd.sequences(pos, 0, [3, 5], 1)
    # Only one checker may leave the head, so 3 and 5 move the same checker.
    assert all(p[0].frm == 0 and p[1].frm == p[0].to for p in plans)
    plans = nd.sequences(pos, 0, [6, 6, 6, 6], 2)
    # 6-6 on the first turn: two checkers off the head to 6; 12 is the other head, shut.
    assert max(len(p) for p in plans) == 2
    assert {s.to for s in plans[0]} == {6}


def test_a_point_with_the_other_sides_checker_is_shut():
    pos = empty()
    pos.checkers[0][0] = 14
    pos.checkers[0][3] = 1
    pos.checkers[1][0] = 14
    pos.checkers[1][nd.track_of(1, 6)] = 1
    steps = nd.single_steps(pos, 0, 3, 1)
    assert all(nd.board_point(0, s.to) != 6 for s in steps)


def test_the_larger_die_when_only_one_can_be_played():
    pos = empty()
    pos.checkers[0][0] = 15
    # Points 1-5 and 8 shut by single checkers of theirs; only a 6 can go (to 6), then nothing.
    for p in (1, 2, 3, 4, 5, 8):
        pos.checkers[1][nd.track_of(1, p)] = 1
    pos.checkers[1][0] = 9
    plans = nd.sequences(pos, 0, [6, 2], 1)
    assert plans and all(len(p) == 1 and p[0].die == 6 for p in plans)


def test_six_in_a_row_needs_one_of_theirs_ahead():
    pos = empty()
    for t in range(1, 6):
        pos.checkers[0][t] = 1
    pos.checkers[0][0] = 10
    pos.checkers[1][0] = 15  # all of theirs at their head: none ahead of a prime on 1..6
    assert not nd.apply(pos, 0, nd.Step(0, 6, 6)).prime_ok(0)
    pos.checkers[1][0] = 14
    pos.checkers[1][nd.track_of(1, 9)] = 1  # one of theirs past the prime (their track 21)
    assert nd.apply(pos, 0, nd.Step(0, 6, 6)).prime_ok(0)


def test_bearing_off_exact_or_from_nearer_when_none_further():
    pos = empty()
    pos.off[0] = 10
    pos.checkers[0][20] = 3
    pos.checkers[0][22] = 2
    pos.checkers[1][0] = 15
    steps = nd.single_steps(pos, 0, 6, 0)
    # A 6 would take a checker off 18: none there, and 20 is the furthest back, so it may go.
    assert any(s.frm == 20 and s.to == nd.OFF for s in steps)
    assert not any(s.frm == 22 and s.to == nd.OFF for s in steps)
    assert any(s.frm == 22 and s.to == nd.OFF for s in nd.single_steps(pos, 0, 2, 0))
    # Not all home: nothing comes off.
    pos.checkers[0][10] = 1
    pos.checkers[0][20] = 2
    assert not any(s.to == nd.OFF for s in nd.single_steps(pos, 0, 4, 0))


@pytest.mark.parametrize("seed", range(5))
def test_owner_against_her_plays_to_the_end(seed):
    game = bg.NardyGame(random.Random(seed))
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    s = call(game, OWNER, op="start")
    rng = random.Random(seed)
    for _ in range(3000):
        if not s["playing"]:
            break
        legal = s["legal"].get("owner")
        assert legal, s["waiting"]
        if legal.get("pass"):
            s = call(game, OWNER, op="act", seat="owner", action="pass")
        else:
            m = rng.choice(legal["move"])
            s = call(game, OWNER, op="act", seat="owner", action="move", at=m["at"], die=m["die"])
        assert "error" not in s, s.get("error")
    assert not s["playing"]
    v = s["view"]
    assert v["off"][v["winner"]] == 15
    # No checker is ever lost or made: 30 on the board and off it.
    assert sum(n for _, n in v["board"]) + sum(v["off"]) == 30


def test_moves_only_on_ones_turn():
    game = bg.NardyGame(random.Random(3))
    call(game, OWNER, op="sit")
    call(game, PASHA, op="sit")
    s = call(game, OWNER, op="start")
    turn = s["waiting"][0]
    other, seat = (PASHA, "guest:a1") if turn == "owner" else (OWNER, "owner")
    s = call(game, other, op="act", seat=seat, action="move", at=5, die=1)
    assert s["error"] == "not your move"


def test_her_play_beats_random_moves_more_often_than_not():
    wins = 0
    for seed in range(8):
        g = nd.Nardy([["me"], ["her"]], random.Random(seed))
        rng = random.Random(100 + seed)
        for _ in range(3000):
            if g.over:
                break
            seat = g.player()
            legal = g.legal(seat)
            if seat == "her":
                move = bot.nardy_move(g.view({"her"}), "her", legal, rng)
            elif legal.get("pass"):
                move = {"action": "pass"}
            else:
                m = rng.choice(legal["move"])
                move = {"action": "move", "at": m["at"], "die": m["die"]}
            g.act(seat, move)
        wins += g.winner == 1
    assert wins >= 6


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself, case D168.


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
        game = bg.NardyGame(random.Random(5), brain)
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
        assert brain.asked >= 5 and game.engine_moved is False

    asyncio.run(go())


def test_every_move_the_engine_could_make_for_her_is_offered_to_her():
    async def go():
        game = bg.NardyGame(random.Random(6))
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


# Roadmap 6.5 item 6 "She sees the whole game" (owner bug 2026-12-20: in Battleship she
# named a wrong number of his ships): every line she hears carries the race, and a tool
# answers "how am I doing?" from the real board.


class _Told:
    def __init__(self):
        self.told = []

    async def publish(self, text, **_):
        self.told.append(text)


class _Params:
    async def result_callback(self, value):
        self.value = value


def _seated(ctx, seed=4):
    game = bg.NardyGame(random.Random(seed), ctx)
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    call(game, PASHA, op="sit", name="Pasha")
    call(game, OWNER, op="start")
    return game


def _play_a_few(game, rng, moves=12):
    async def go():
        for _ in range(moves):
            await game.settled()
            if not game.playing:
                break
            seat = next(s for s in game.waiting() if s != "her")
            caller = OWNER if seat == "owner" else PASHA
            move = rng.choice(game.options(seat, game.legal(seat)))
            await game.call({**caller, "op": "act", "seat": seat, **move})
        await game.settled()

    asyncio.run(go())


def _pips(g, side):
    return sum((24 - t) * n for t, n in enumerate(g.pos.checkers[side]))


def test_every_line_she_hears_carries_the_real_race():
    ctx = _Told()
    game = _seated(ctx)
    _play_a_few(game, random.Random(1))
    g = game.game
    mine = g.side_of("her")
    text = game.situation("her")
    assert f"My side (I and Nazar): {g.pos.off[mine]} of 15 checkers borne off" in text
    assert f"Pasha's side: {g.pos.off[1 - mine]} of 15 checkers borne off" in text
    assert f"{_pips(g, mine)} pips left to go" in text and f"{_pips(g, 1 - mine)} pips left to go" in text
    gap = _pips(g, 1 - mine) - _pips(g, mine)
    if gap:
        leader = "My side" if gap > 0 else "Pasha's side"
        assert f"{leader} is ahead in the race by {abs(gap)} pip" in text
    else:
        assert "The race is even." in text
    who = {"her": "I", "owner": "Nazar", "guest:a1": "Pasha"}[g.player()]
    assert f"Next to move: {who}, with {g.rolled[0]}-{g.rolled[1]} rolled." in text
    # Her own side is first person, never "you"/"your" (aisuka D180, BG17).
    assert "you" not in text.lower() and "your" not in text.lower()
    lines = [t for t in ctx.told if t.startswith(("At the nardy table", "A game of nardy starts"))]
    assert lines and all(" Now: My side (I and Nazar): " in t for t in lines)


def test_the_situation_is_told_from_each_players_side():
    game = _seated(None)
    _play_a_few(game, random.Random(2), moves=6)
    g = game.game
    pasha = g.side_of("guest:a1")
    for_owner = game.situation("owner")
    for_pasha = game.situation("guest:a1")
    assert "My side (I and Aiko):" in for_owner and "Pasha's side:" in for_owner
    assert f"My side: {g.pos.off[pasha]} of 15" in for_pasha and "Nazar and Aiko's side:" in for_pasha
    assert "I and" not in for_pasha


def test_the_end_of_the_game_names_the_winner_and_a_mars():
    game = _seated(None)
    g = game.game
    g.winner, g.mars = g.side_of("guest:a1"), True
    g.pos.off[g.winner] = 15
    assert "The game is over: my side won with a «марс»" in game.situation("guest:a1")
    assert "The game is over: Pasha's side won with a «марс»" in game.situation("her")


def test_her_situation_tool_answers_from_the_board_and_says_when_no_game_is_on():
    bg.GAME = bg.NardyGame(random.Random(1))
    params = _Params()
    asyncio.run(bg.nardy_situation(params))
    assert params.value == {"situation": "No game of nardy is going on."}
    bg.GAME = _seated(None)
    asyncio.run(bg.nardy_situation(params))
    assert "0 of 15 checkers borne off, 0 more in the home, 360 pips left" in params.value["situation"]
    bg.GAME = None


def test_she_hears_no_score_of_a_game_at_a_friends_table():
    ctx = _Told()
    game = _seated(ctx)
    asyncio.run(game.call({"op": "news", "host": "Pasha", "event": "game", "outcome": "you won"}))
    asyncio.run(game.settled())
    assert "Now:" not in ctx.told[-1]


def test_her_plan_may_be_said_because_nothing_is_hidden():
    """aisuka D220: only a game with nothing hidden hands her plan to speak."""
    assert bg.NardyGame.open_information is True


def test_her_options_use_the_board_names():
    """aisuka D222: options 0-based, the news 1-based: «с 13-й … на 12-й держу» for one point."""
    game = bg.NardyGame()
    move = {"action": "move", "die": 6, "at": 12}
    place = game.label(move).split()[-1]
    assert place in game.describe(move) and "=" not in game.label(move)
