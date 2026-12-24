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


# Roadmap 6.5 item 6 "She sees the whole game" (owner bug 2026-12-20: in Battleship she
# named a wrong number of his ships): every line she hears carries the score, and a tool
# answers "how am I doing?" from the real board.


class _Told:
    def __init__(self):
        self.told = []

    async def publish(self, text, **_):
        self.told.append(text)


class _Params:
    async def result_callback(self, value):
        self.value = value


def _play_a_few(game, rng, moves=6):
    async def go():
        for _ in range(moves):
            await game.settled()
            if not game.playing:
                break
            seat = next(s for s in game.waiting() if s != "her")
            caller = OWNER if seat == "owner" else PASHA
            cells = game.legal(seat)["place"]
            await game.call({**caller, "op": "act", "seat": seat, "action": "place", "cell": rng.choice(cells)})
        await game.settled()

    asyncio.run(go())


def _seated(ctx):
    game = rv.ReversiGame(random.Random(4), ctx)
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    call(game, PASHA, op="sit", name="Pasha")
    call(game, OWNER, op="start")
    return game


def test_every_line_she_hears_carries_the_real_disc_count():
    ctx = _Told()
    game = _seated(ctx)
    _play_a_few(game, random.Random(1))
    dark, light = bd.counts(game.game.board)
    mine = game.game.side_of("her")
    text = game.situation("her")
    assert f"Your side ({rv.COLOURS[mine]}, you and Nazar): {(dark, light)[mine]} discs." in text
    assert f"Pasha's side ({rv.COLOURS[1 - mine]}): {(dark, light)[1 - mine]} discs." in text
    assert f"{64 - dark - light} cells empty." in text
    gap = (dark, light)[mine] - (dark, light)[1 - mine]
    if gap:
        leader = "Your side" if gap > 0 else "Pasha's side"
        assert f"{leader} leads by {abs(gap)} disc" in text
    else:
        assert "The discs are even." in text
    who = game.game.player()
    assert f"Next to move: {'you' if who == 'her' else {'owner': 'Nazar', 'guest:a1': 'Pasha'}[who]}." in text
    lines = [t for t in ctx.told if t.startswith("At the reversi table")]
    assert lines and all(" Now: Your side (" in t for t in lines)
    assert ctx.told[0].startswith("A game of reversi starts") and " Now: " in ctx.told[0]


def test_the_situation_is_told_from_each_players_side():
    game = _seated(None)
    _play_a_few(game, random.Random(2), moves=4)
    dark, light = bd.counts(game.game.board)
    pasha = game.game.side_of("guest:a1")
    for_owner = game.situation("owner")
    for_pasha = game.situation("guest:a1")
    assert f"Your side ({rv.COLOURS[1 - pasha]}, you and Aiko)" in for_owner and "Pasha's side" in for_owner
    assert "Nazar and Aiko's side" in for_pasha and "you and" not in for_pasha
    assert f"Your side ({rv.COLOURS[pasha]}): {(dark, light)[pasha]} discs." in for_pasha


def test_her_situation_tool_answers_from_the_board_and_says_when_no_game_is_on():
    rv.GAME = rv.ReversiGame(random.Random(1))
    params = _Params()
    asyncio.run(rv.reversi_situation(params))
    assert params.value == {"situation": "No game of reversi is going on."}
    rv.GAME = _seated(None)
    asyncio.run(rv.reversi_situation(params))
    assert "you and Nazar" in params.value["situation"] and "2 discs" in params.value["situation"]
    rv.GAME = None


def test_she_hears_no_score_of_a_game_at_a_friends_table():
    ctx = _Told()
    game = _seated(ctx)
    asyncio.run(game.call({"op": "news", "host": "Pasha", "event": "game", "outcome": "you won"}))
    asyncio.run(game.settled())
    assert "Now:" not in ctx.told[-1]


def test_the_end_of_the_game_names_the_winner_and_the_final_score():
    game = _seated(None)
    g = game.game
    g.board = [[bd.EMPTY] * 8 for _ in range(8)]
    g.board[0][0], g.board[0][1] = 0, 1
    g.board[7][7] = 1
    g.turn = 0
    g.mover = [0, 0]
    seat = g.player()
    g.act(seat, {"cell": [0, 2]})
    text = game.situation("guest:a1" if g.side_of("guest:a1") == 0 else "owner")
    assert text.endswith("The game is over: your side won, 3:1.") and ": 1 disc." in text


class _Kept(_Told):
    def __init__(self):
        super().__init__()
        self.kept = []

    async def record_game(self, game, players):
        self.kept.append((game, players))
        return 1


def test_a_finished_game_is_kept_for_the_ratings():
    """SDK 1.25 (aisuka D185): the table reports who won when the game ends."""
    ctx = _Kept()
    game = _seated(ctx)
    g = game.game
    g.over, g.winner = True, g.side_of("owner")

    async def end():
        game.changed()
        await game.settled()
        game.changed()
        await game.settled()

    asyncio.run(end())
    ((name, players),) = ctx.kept
    by_role = {p["role"]: p["outcome"] for p in players}
    assert by_role["owner"] == "win" and by_role["her"] == "win" and by_role["friend"] == "loss"


def test_her_plan_may_be_said_because_nothing_is_hidden():
    """aisuka D220: only a game with nothing hidden hands her plan to speak."""
    assert rv.ReversiGame.open_information is True


def test_her_options_use_the_board_names():
    """aisuka D222: options 0-based, the news 1-based: «с 13-й … на 12-й держу» for one point."""
    game = rv.ReversiGame()
    move = {"action": "place", "cell": [4, 0]}
    place = game.label(move).split()[-1]
    assert place in game.describe(move) and "=" not in game.label(move)
