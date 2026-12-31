"""Battleship plugin: the fleet rules, sides from who sits, turns, her shots, hidden ships."""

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
            "battleship_game",
            ROOT / "battleship_game" / "__init__.py",
            submodule_search_locations=[str(ROOT / "battleship_game")],
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["battleship_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


bs = _load()
fleet = sys.modules["battleship_game.fleet"]
bot = sys.modules["battleship_game.bot"]

OWNER = {
    "from": {
        "id": "owner",
        "name": "",
        "owner": True,
        "companion": {"name": "Aiko", "gender": "female", "body": True},
    }
}
PASHA = {"from": {"id": "guest:a1", "name": "Pasha", "owner": False}}


def call(game, who, **request):
    return asyncio.run(game.call({**who, **request}))


@pytest.mark.parametrize("seed", range(30))
def test_random_fleets_are_always_legal(seed):
    ships = fleet.place_fleet(random.Random(seed))
    assert fleet.fleet_problems(ships) == ""


def test_fleet_rules():
    good = fleet.place_fleet(random.Random(1))
    assert "touch" in fleet.fleet_problems(
        good[:-1] + [[(good[0][0][0], good[0][0][1])]]
    )
    assert "straight" in fleet.fleet_problems(
        [[(0, 0), (1, 1), (2, 2), (3, 3)]] + good[1:]
    )
    assert "1x4" in fleet.fleet_problems(good[1:])


def test_a_hit_shoots_again_a_miss_passes_and_a_sunk_ship_clears_around():
    b = fleet.Battle([["owner"], ["her"]], random.Random(2))
    rng = random.Random(0)
    b.act("owner", {"action": "ready"}, rng)
    b.act("her", {"action": "ready"}, rng)
    sea = b.seas[1]
    one = next(s for s in sea.ships if len(s) == 1)[0]
    assert b.act("owner", {"action": "fire", "cell": list(one)}, rng) == "sunk"
    assert b.waiting() == ["owner"]
    assert fleet.around([one]) <= sea.cleared
    with pytest.raises(ValueError):
        b.act(
            "owner",
            {"action": "fire", "cell": list(next(iter(fleet.around([one]))))},
            rng,
        )
    empty = next(
        (r, c)
        for r in range(10)
        for c in range(10)
        if not sea.ship_at((r, c)) and (r, c) not in sea.cleared
    )
    assert b.act("owner", {"action": "fire", "cell": list(empty)}, rng) == "miss"
    assert b.waiting() == ["her"]


def test_teammates_take_the_sides_shots_in_turn():
    b = fleet.Battle([["owner", "her"], ["guest:a1"]], random.Random(3))
    rng = random.Random(0)
    assert sorted(b.waiting()) == [
        "guest:a1",
        "owner",
    ]  # each side's first seat sets the ships
    b.act("owner", {"action": "ready"}, rng)
    b.act("guest:a1", {"action": "ready"}, rng)
    sea = b.seas[1]
    hits = [c for s in sea.ships if len(s) == 4 for c in s]
    b.act("owner", {"action": "fire", "cell": list(hits[0])}, rng)
    assert b.waiting() == ["her"]


def test_her_shots_hunt_a_wounded_ship_along_its_line():
    view = {
        "sides": [["owner"], ["her"]],
        "seas": [
            {"hits": [[4, 4], [4, 5]], "misses": [], "cleared": [], "sunk": []},
            {},
        ],
    }
    legal = {
        "fire": [
            [r, c]
            for r in range(10)
            for c in range(10)
            if (r, c) not in ((4, 4), (4, 5))
        ]
    }
    for seed in range(10):
        move = bot.fire_move(view, "her", legal, random.Random(seed))
        assert move["cell"] in ([4, 3], [4, 6])


def test_owner_against_her_to_the_end_never_shows_her_ships():
    game = bs.Battleship(random.Random(5))
    call(game, OWNER, op="sit", name="Nazar", companion=True)
    s = call(game, OWNER, op="start")
    assert s["playing"] and s["waiting"] == ["owner"]  # she set her ships already
    assert "ships" in s["view"]["seas"][0] and "ships" not in s["view"]["seas"][1]
    s = call(game, OWNER, op="act", seat="owner", action="shuffle")
    s = call(game, OWNER, op="act", seat="owner", action="ready")
    rng = random.Random(1)
    for _ in range(300):
        if not s["playing"]:
            break
        cells = s["legal"]["owner"]["fire"]
        s = call(
            game, OWNER, op="act", seat="owner", action="fire", cell=rng.choice(cells)
        )
    assert not s["playing"]
    assert s["view"]["winner"] in (0, 1)
    assert "ships" in s["view"]["seas"][1]  # both fleets shown once it is over


def test_a_friend_sees_only_their_own_fleet_and_three_people_cannot_start():
    game = bs.Battleship(random.Random(6))
    call(game, OWNER, op="sit", name="Nazar")
    call(game, PASHA, op="sit", name="Pasha")
    s = call(game, PASHA, op="start")
    assert s["playing"]
    assert "ships" not in s["view"]["seas"][0] and "ships" in s["view"]["seas"][1]
    game2 = bs.Battleship(random.Random(7))
    call(game2, OWNER, op="sit", companion=True)
    call(game2, PASHA, op="sit")
    call(game2, {"from": {"id": "guest:b2", "name": "Ira", "owner": False}}, op="sit")
    s = call(game2, OWNER, op="start")
    assert "two sides" in s["error"]


def test_cell_names_read_like_on_paper():
    assert bot.cell_name([0, 0]) == "А1"
    assert bot.cell_name([9, 9]) == "К10"


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself, case D171.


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
        game = bs.Battleship(random.Random(5), brain)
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
        game = bs.Battleship(random.Random(6))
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
                key = lambda m: {
                    k: v
                    for k, v in m.items()
                    if k != "amount" or m.get("action") == "raise"
                }
                assert any(
                    key(move).items() <= o.items() or key(o).items() <= move.items()
                    for o in offered
                ), (
                    move,
                    offered,
                )
                await game.call(
                    {**OWNER, "op": "act", "seat": seat, **move}
                ) if seat != "her" else None
                break
            else:
                break

    asyncio.run(go())


def test_she_knows_how_the_battle_stands_in_every_line_and_when_asked():
    """Owner bug 2026-12-20: she named a wrong number of his ships; every line and a tool carry the counts."""
    told = []

    class Ctx:
        async def publish(self, text, **_):
            told.append(text)

    async def go():
        game = bs.Battleship(random.Random(3), Ctx())
        await game.call({**OWNER, "op": "sit", "name": "Nazar", "companion": True})
        await game.call({**OWNER, "op": "start"})
        await game.call({**OWNER, "op": "act", "seat": "owner", "action": "ready"})
        b = game.battle
        her = b.side_of("her")
        # Sink two of the owner's ships by hand: the 4-deck and a 1-deck.
        owner_sea = b.seas[1 - her]
        four = next(s for s in owner_sea.ships if len(s) == 4)
        one = next(s for s in owner_sea.ships if len(s) == 1)
        owner_sea.shots |= set(four) | set(one)
        text = game.situation("her")
        assert "Nazar's fleet: 8 of 10 ships afloat, 15 of 20 decks not hit." in text
        assert "My fleet: 10 of 10 ships afloat, 20 of 20 decks not hit." in text
        assert "I am ahead." in text
        # Her own side is first person, never "your"/"this side" — the model read those as
        # the person's and swapped the counts (D180).
        assert "your" not in text.lower() and "this side" not in text.lower()
        assert b.lead(her) == 0.25 and game.view({"owner"})["lead"][her] == 0.25
        game.tell("At the Battleship table: You fired at А1.", False)
        await game.settled()
        assert (
            told
            and "Now: My fleet" in told[-1]
            and "Nazar's fleet: 8 of 10" in told[-1]
        )

        class Params:
            async def result_callback(self, value):
                self.value = value

        bs.GAME = game
        params = Params()
        await bs.battleship_situation(params)
        assert "8 of 10 ships afloat" in params.value["situation"]

    asyncio.run(go())


def test_she_hears_whether_each_shot_hit():
    """aisuka D219 live 2026-12-24: she was told only the cells she fired at
    and guessed the rest: «три мимо» after a hit, a sunk ship and one miss."""
    game = bs.Battleship()
    for result, words in (("miss", "a miss"), ("hit", "a hit"), ("sunk", "sunk a ship")):
        assert words in game.describe({"action": "fire", "cell": [0, 0], "result": result})
    assert game.describe({"action": "fire", "cell": [0, 0]}).startswith("fired at")
