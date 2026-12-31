"""Cards plugin: hold'em and durak engines, seats, hidden hands, her moves (cases D143, M167)."""

import asyncio
import importlib.util
import random
import re
import sys
from pathlib import Path

import pytest
from aiko.sdk.table import Seat

ROOT = Path(__file__).resolve().parents[1] / "server"


def _load():
    sys.path.insert(0, str(ROOT))
    try:
        spec = importlib.util.spec_from_file_location(
            "cards_game", ROOT / "cards_game" / "__init__.py", submodule_search_locations=[str(ROOT / "cards_game")]
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["cards_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


cards = _load()
Room = cards.Room
durak_move = sys.modules["cards_game.bots"].durak_move
holdem_move = sys.modules["cards_game.bots"].holdem_move
Durak = sys.modules["cards_game.durak"].Durak
_holdem = sys.modules["cards_game.holdem"]
Holdem, best_hand, hand_name, score5 = _holdem.Holdem, _holdem.best_hand, _holdem.hand_name, _holdem.score5

OWNER = {"from": {"id": "owner", "name": "", "owner": True, "companion": {"name": "Айко", "gender": "female", "body": True}}}
PASHA = {"from": {"id": "guest:a1", "name": "Паша", "owner": False}}
VERA = {"name": "Вера", "gender": "female", "body": True}


def run(coro):
    return asyncio.run(coro)


# ---- hold'em ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("cards", "name"),
    [
        (["As", "Ks", "Qs", "Js", "Ts"], "straight flush"),
        (["9c", "9d", "9h", "9s", "2c"], "four of a kind"),
        (["3c", "3d", "3h", "2s", "2c"], "full house"),
        (["2h", "7h", "9h", "Jh", "Kh"], "flush"),
        (["Ah", "2c", "3d", "4s", "5h"], "straight"),
        (["7c", "7d", "7h", "Ks", "2c"], "three of a kind"),
        (["7c", "7d", "Kh", "Ks", "2c"], "two pair"),
        (["7c", "7d", "Qh", "Ks", "2c"], "pair"),
        (["7c", "9d", "Qh", "Ks", "2c"], "high card"),
    ],
)
def test_hands_are_named(cards, name):
    assert hand_name(score5(cards)) == name


def test_the_wheel_is_the_lowest_straight_and_kickers_count():
    assert score5(["Ah", "2c", "3d", "4s", "5h"]) < score5(["2h", "3c", "4d", "5s", "6h"])
    assert score5(["Ac", "Ad", "Kh", "7s", "2c"]) > score5(["Ac", "Ad", "Qh", "7s", "2c"])
    assert best_hand(["Ah", "Kh", "2h", "7h", "9h", "9c", "9d"])[0][0] == 5


def test_a_hand_of_holdem_from_blinds_to_showdown_keeps_every_chip():
    game = Holdem(["a", "b", "c"], random.Random(1))
    game.deal()
    total = sum(p.stack + p.put_in for p in game.players)
    for _ in range(50):
        seat = game.to_act()
        if not seat:
            break
        legal = game.legal(seat)
        game.act(seat, "check" if legal.get("check") else "call")
    assert game.street == "showdown"
    assert sum(p.stack for p in game.players) == total == 3000


def test_side_pots_pay_the_short_all_in_only_what_it_covered():
    game = Holdem(["a", "b", "c"], random.Random(2))
    game.players[0].stack = 100
    game.deal()
    # Everyone all in: a has only 100.
    for _ in range(10):
        seat = game.to_act()
        if not seat:
            break
        game.act(seat, "allin")
    assert game.street == "showdown"
    won = game.last_result["won"]
    assert sum(won.values()) == 100 + 1000 + 1000
    assert won.get("a", 0) <= 300


def test_folding_gives_the_pot_to_the_last_one_in():
    game = Holdem(["a", "b"], random.Random(3))
    game.deal()
    seat = game.to_act()
    game.act(seat, "fold")
    other = "b" if seat == "a" else "a"
    assert game.last_result["won"] == {other: 30}
    assert game.player(other).stack == 1010


def test_holdem_bot_always_picks_a_legal_move():
    rng = random.Random(4)
    game = Holdem(["a", "b", "c", "d"], rng)
    for _hand in range(3):
        game.deal()
        while game.to_act():
            seat = game.to_act()
            move = holdem_move(game.view({seat}), seat, game.legal(seat), rng)
            game.act(seat, move["action"], move.get("amount", 0))
        if game.winner:
            break


# ---- durak --------------------------------------------------------------------


def test_durak_deals_six_each_and_names_trumps_by_the_bottom_card():
    game = Durak(["a", "b", "c"], random.Random(5))
    assert all(len(p.hand) == 6 for p in game.players)
    assert len(game.deck) == 36 - 18
    assert game.trump == game.trump_card[1]
    assert game.defender == game._next_in(game.attacker)


def test_a_card_beats_by_suit_and_trump():
    game = Durak(["a", "b"], random.Random(6))
    game.trump = "h"
    assert game.beats("6s", "9s") and not game.beats("9s", "6s")
    assert game.beats("As", "6h") and not game.beats("6h", "As")
    assert not game.beats("6s", "9c")


def test_bots_play_whole_games_of_durak_to_one_durak():
    for seed in range(6):
        rng = random.Random(seed)
        seats = ["a", "b", "c", "d"][: 2 + seed % 3]
        game = Durak(seats, rng)
        for _ in range(2000):
            if game.over:
                break
            moved = False
            for seat in list(game.waiting_for()):
                move = durak_move(game.view({seat}), seat, game.legal(seat), rng)
                if move:
                    game.act(seat, move["action"], move.get("card", ""), move.get("target", -1))
                    moved = True
                    break
            assert moved, game.view({s for s in seats})
        assert game.over
        cards = len(game.discard) + sum(len(p.hand) for p in game.players)
        assert cards == 36


def test_taking_gives_the_defender_every_card_and_skips_their_turn():
    game = Durak(["a", "b", "c"], random.Random(7))
    attacker, defender = game.attacker, game.defender
    card = game.legal(attacker)["attack"][0]
    game.act(attacker, "attack", card)
    game.act(defender, "take")
    for seat in list(game.waiting_for()):
        game.act(seat, "pass")
    assert card in game.player(defender).hand
    assert game.attacker == game._next_in(defender)


def _last_beat(seed=7):
    """A bout in which the thrown-in card is beaten and nobody can add another; (game, attacker, defender)."""
    game = Durak(["owner", "her"], random.Random(seed))
    game.attacker, game.defender, game.trump = "owner", "her", "h"
    game.player("owner").hand = ["7c", "7s", "Kd", "Qd", "Ad", "9d"]
    game.player("her").hand = ["8c", "8s", "6d", "Td", "Jd", "6h"]
    game._start_bout()
    game.act("owner", "attack", "7c")
    game.act("her", "defend", "8c", 0)
    game.act("owner", "attack", "7s")
    return game


def test_a_bout_that_ends_with_the_beat_still_says_what_beat_the_last_card():  # case CD18
    """Owner, 2026-12-28: the second card he threw in was beaten and swept off at once; he never saw with what."""
    game = _last_beat()
    assert game.view({"owner"})["last_bout"] is None
    game.act("her", "defend", "8s", 1)
    view = game.view({"owner"})
    assert view["table"] == []  # nothing left to throw in, so the bout ends with the beat
    assert view["last_bout"] == {
        "n": 1,
        "by": "her",
        "how": "beaten",
        "table": [{"attack": "7c", "defend": "8c"}, {"attack": "7s", "defend": "8s"}],
    }


def test_a_taken_bout_says_which_cards_were_taken():  # case CD18
    game = _last_beat()
    game.act("her", "take")
    last = game.view({"owner"})["last_bout"]
    assert (last["n"], last["by"], last["how"]) == (1, "her", "taken")
    assert last["table"][1] == {"attack": "7s", "defend": ""}


def test_her_brain_is_shown_only_the_table_as_it_is():  # case CD18
    room = cards.Room("durak", random.Random(3))
    seen = room.position({"table": [], "last_bout": {"n": 1, "table": [{"attack": "7c", "defend": "8c"}]}}, "her")
    assert "last_bout" not in seen and "8c" not in seen


def test_she_hears_which_card_she_beat_and_that_the_bout_ended():  # case CD19
    """Owner's game, 2026-12-28: «You beat a card with Js. You put 6d on the table» read as one bout."""
    room = cards.Room("durak", random.Random(3))
    room.engine = _last_beat()
    move = {"action": "defend", "card": "8s", "target": 1}
    room.play("her", move)
    said = room.describe(move)
    assert said == "beat the seven of spades with the eight of spades, and that ended the bout"
    room.engine = _last_beat()
    room.engine.player("owner").hand += ["8h"]  # the owner can still throw one in
    room.play("her", move := {"action": "defend", "card": "8s", "target": 1})
    assert room.describe(move) == "beat the seven of spades with the eight of spades"


def test_she_hears_who_does_what_next():  # case CD19
    """Live check 2026-12-29: «ну-ка, бей» with nothing left to beat, and a win told as a loss."""
    room = cards.Room("durak", random.Random(3))
    e = room.engine = _last_beat()
    room.on = True
    room.table.seats = [Seat("owner", "NZ", "person", "owner"), Seat("her", "Aiko", "companion", "owner")]
    assert room.next_step("her") == "Next to move: I, to beat the seven of spades or take the cards."
    e.player("owner").hand += ["8h"]
    e.act("her", "defend", "8s", 1)
    assert room.next_step("her") == (
        "Next to move: NZ; nothing is left to beat; they may only add a card of a rank on the table or pass."
    )
    e.act("owner", "pass")
    assert room.next_step("her") == (
        "No card is on the table. Next to move: I, with a new attack; it is my own turn, not theirs."
    )
    assert room.next_step("owner") == (
        "No card is on the table. Next to move: Aiko, with a new attack; they have not put a card down yet."
    )
    assert room.next_step("her") in room.situation("her")
    e.act("her", "attack", "6d")
    assert room.next_step("her") == "Next to move: NZ, to beat the six of diamonds or take the cards."


@pytest.mark.parametrize(
    ("durak", "end"),
    [
        ("owner", "I won, I got rid of my cards; NZ lost and is the durak (the fool)."),
        ("her", "I lost and am the durak (the fool)."),
        ("", "a draw, nobody is the durak."),
    ],
)
def test_the_end_says_whether_she_won(durak, end):  # case CD19
    room = cards.Room("durak", random.Random(3))
    room.engine = _last_beat()
    room.table.seats = [Seat("owner", "NZ", "person", "owner"), Seat("her", "Aiko", "companion", "owner")]
    room.engine.over, room.engine.durak = True, durak
    assert room.news() == ([f"The game is over: {end}"], True)


def test_no_line_asks_her_to_guess_the_persons_gender():  # case CD19
    for game in ("durak", "poker"):
        hint = cards.GAMES[game].react_hint
        # An example of what not to say was said back (live check 2026-12-29).
        assert "man or a woman" in hint and "припасла" not in hint and "ты снял" not in hint


def test_every_beat_in_whole_games_follows_the_rules():  # case CD18
    """A lower card, or another suit that is no trump, never beats, and no bout ends unseen."""
    for seed in range(20):
        rng = random.Random(seed)
        game = Durak(["a", "b"], rng)
        ended = 0
        for _ in range(2000):
            if game.over:
                break
            seat = game.waiting_for()[0]
            move = durak_move(game.view({seat}), seat, game.legal(seat), rng)
            game.act(seat, move["action"], move.get("card", ""), move.get("target", -1))
            last = game.view({seat})["last_bout"]
            if last and last["n"] != ended:
                assert last["n"] == ended + 1
                ended = last["n"]
                beats = [game.beats(p["attack"], p["defend"]) for p in last["table"] if p["defend"]]
                assert all(beats) and (last["how"] == "taken" or len(beats) == len(last["table"]))
        assert game.over and ended == sum("bout" in x for x in game.log)


# ---- the table ------------------------------------------------------------------


def test_each_caller_sees_only_their_seats_cards():
    room = Room("poker", random.Random(8))
    run(room.call({**OWNER, "op": "sit", "companion": True, "name": "Назар"}))
    run(room.call({**PASHA, "op": "sit", "companion": VERA}))
    state = run(room.call({**PASHA, "op": "start"}))
    seats = [s["id"] for s in state["seats"]]
    assert seats == ["owner", "her", "guest:a1", "guest:a1:companion"]
    players = {p["seat"]: p["cards"] for p in state["view"]["players"]}
    assert "??" not in players["guest:a1"] and "??" not in players["guest:a1:companion"]
    assert players["owner"] == ["??", "??"] and players["her"] == ["??", "??"]
    mine = run(room.call({**OWNER, "op": "state"}))
    owner_view = {p["seat"]: p["cards"] for p in mine["view"]["players"]}
    assert "??" not in owner_view["owner"] and owner_view["her"] == ["??", "??"]


def test_nobody_acts_for_another_seat_and_she_plays_herself():
    room = Room("durak", random.Random(9))
    run(room.call({**OWNER, "op": "sit", "companion": True}))
    run(room.call({**PASHA, "op": "sit"}))
    state = run(room.call({**OWNER, "op": "start"}))
    assert "her" not in state["waiting"]
    waiting = state["waiting"][0]
    other = OWNER if waiting == "guest:a1" else PASHA
    answer = run(room.call({**other, "op": "act", "seat": waiting, "action": "take"}))
    assert answer["error"] == "not your seat"
    answer = run(room.call({**OWNER, "op": "act", "seat": "her", "action": "take"}))
    assert answer["error"] == "not your seat"


def test_a_friends_companion_is_decided_at_home():
    room = Room("durak", random.Random(10))
    game = Durak(["x", "guest:a1:companion"], random.Random(10))
    seat = game.waiting_for()[0]
    answer = run(room.call({**OWNER, "op": "decide", "seat": seat, "view": game.view({seat}), "legal": game.legal(seat), "host": "Паша"}))
    assert answer["move"]["action"] in ("attack", "defend", "take", "pass")
    hello = run(room.call({**OWNER, "op": "hello"}))
    assert hello["companion"]["name"] == "Айко"


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself, case D173.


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
        game = cards.DurakGame(random.Random(5), brain)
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
        game = cards.DurakGame(random.Random(6))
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


def test_her_poker_choices_cover_fold_call_and_raises_from_least_to_all_in():  # case D172
    game = cards.Poker(random.Random(1))
    offered = game.options("her", {"fold": True, "call": 20, "raise": [40, 200]})
    assert [game.label(m) for m in offered] == [
        "fold",
        "call 20",
        "raise to 40",
        "raise to 200",
    ]
    assert game.options("her", {"fold": False, "check": True}) == [{"action": "check"}]


# Roadmap 6.5 item 6 "She sees the whole game" (owner bug 2026-12-20: in Battleship she
# named a wrong number of his ships): every line she hears carries the table as it stands,
# and a tool answers "how am I doing?" from it, never naming a card in anyone's hand.


class _Told:
    def __init__(self):
        self.told = []

    async def publish(self, text, **_):
        self.told.append(text)


class _Params:
    async def result_callback(self, value):
        self.value = value


def _seated(game, ctx, seed):
    room = cards.GAMES[game](random.Random(seed), ctx)
    run(room.call({**OWNER, "op": "sit", "companion": True, "name": "Назар"}))
    run(room.call({**PASHA, "op": "sit", "name": "Паша"}))
    run(room.call({**OWNER, "op": "start"}))
    return room


def _play_a_few(room, rng, moves):
    async def go():
        for _ in range(moves):
            await room.settled()
            if not room.playing:
                break
            seat = next((s for s in room.waiting() if s != "her"), None)
            if seat is None:
                break
            caller = OWNER if seat == "owner" else PASHA
            move = room.bot_move(room.view({seat}), seat, room.legal(seat))
            await room.call({**caller, "op": "act", "seat": seat, **move})
        await room.settled()

    run(go())


def _no_card_in_any_hand(text, hands):
    tokens = set(re.findall(r"\b[2-9TJQKA][shdc]\b", text))
    assert not tokens & {c for hand in hands for c in hand}, tokens


def test_poker_every_line_she_hears_carries_the_real_chips():
    ctx = _Told()
    room = _seated("poker", ctx, 11)
    _play_a_few(room, random.Random(1), 3)
    e = room.engine
    text = room.situation("her")
    stacks = {p.seat: p.stack for p in e.players}
    assert text.startswith(f"Chips (not counting the pot): I {stacks['her']}")
    assert f"Назар {stacks['owner']}" in text and f"Паша {stacks['guest:a1']}" in text
    # Her own side is first person, never "you"/"your" — the model read those as the
    # person's and swapped the counts (aisuka D180, CD20).
    assert "you" not in text.lower() and "your" not in text.lower()
    if e.in_progress:
        assert f"the pot is {e.pot()} chip" in text and f"Hand {e.hand_no}, {e.street}" in text
    _no_card_in_any_hand(text, [p.cards for p in e.players])
    lines = [t for t in ctx.told if t.startswith(("At the poker table", "A game of poker starts"))]
    assert lines and all(" Now: Chips (not counting the pot): I " in t for t in lines)
    for t in lines:
        _no_card_in_any_hand(t.split(" Now: ")[1], [p.cards for p in e.players])


def test_poker_situation_is_told_from_each_players_side_and_hides_every_hand():
    room = _seated("poker", None, 12)
    e = room.engine
    for seat in ("owner", "guest:a1", "her"):
        text = room.situation(seat)
        assert text.startswith("Chips (not counting the pot): I " + str(e.player(seat).stack))
        _no_card_in_any_hand(text, [p.cards for p in e.players])
    assert "Айко" in room.situation("owner") and "Назар" in room.situation("guest:a1")
    assert "Next to act: " in room.situation("owner")


def test_poker_says_who_leads_and_who_won():
    room = _seated("poker", None, 13)
    e = room.engine
    e.player("guest:a1").stack += 500
    assert "Most chips: Паша." in room.situation("her")
    assert "Most chips: I." in room.situation("guest:a1")
    for p in e.players:
        p.stack, p.cards, p.folded = (3000 if p.seat == "her" else 0), [], False
    e.street = "showdown"
    assert "The game is over: I won every chip." in room.situation("her")
    assert "The game is over: Айко won every chip." in room.situation("owner")


def test_durak_every_line_she_hears_carries_the_real_table():
    ctx = _Told()
    room = _seated("durak", ctx, 21)
    _play_a_few(room, random.Random(2), 8)
    e = room.engine
    text = room.situation("her")
    n = {p.seat: len(p.hand) for p in e.players}
    assert text.startswith(f"Cards in hand: I {n['her']}, Назар {n['owner']}, Паша {n['guest:a1']}.")
    assert f"Trumps are {cards.SUIT_NAMES[e.trump]}" in text
    if e.deck:
        assert f"The deck has {len(e.deck)} card" in text
    # Her own side is first person, never "you"/"your" (aisuka D180, CD20).
    assert "you" not in text.lower() and "your" not in text.lower()
    _no_card_in_any_hand(text, [p.hand for p in e.players])
    lines = [t for t in ctx.told if t.startswith(("At the durak table", "A game of durak starts"))]
    assert lines and all(" Now: Cards in hand: I " in t for t in lines)
    for t in lines[-1:]:
        _no_card_in_any_hand(t.split(" Now: ")[1], [p.hand for p in e.players])


def test_durak_situation_is_told_from_each_players_side_and_hides_every_hand():
    room = _seated("durak", None, 22)
    e = room.engine
    for seat in ("owner", "guest:a1", "her"):
        text = room.situation(seat)
        assert text.startswith(f"Cards in hand: I {len(e.player(seat).hand)}, ")
        _no_card_in_any_hand(text, [p.hand for p in e.players])
    attacker = room.situation(e.attacker)
    assert "I attack, " in attacker


def test_durak_names_the_durak_at_the_end():
    room = _seated("durak", None, 23)
    e = room.engine
    e.over, e.durak, e.order = True, "owner", ["her", "guest:a1"]
    assert "The game is over: I am the durak." in room.situation("owner")
    assert "The game is over: Назар is the durak." in room.situation("her")
    assert "Out of the game (no cards left): I, Паша." in room.situation("her")


def test_her_situation_tools_answer_from_the_tables():
    cards.ROOMS.clear()
    params = _Params()
    run(cards.poker_situation(params))
    assert params.value == {"situation": "No game of poker is going on."}
    run(cards.durak_situation(params))
    assert params.value == {"situation": "No game of durak is going on."}
    cards.ROOMS["durak"] = _seated("durak", None, 24)
    run(cards.durak_situation(params))
    e = cards.ROOMS["durak"].engine
    assert params.value["situation"].startswith(f"Cards in hand: I {len(e.player('her').hand)}, Назар 6, Паша 6.")
    cards.ROOMS.clear()


def test_she_hears_no_score_of_a_game_at_a_friends_table():
    ctx = _Told()
    room = _seated("durak", ctx, 25)
    run(room.call({"op": "news", "host": "Паша", "event": "game", "outcome": "you won"}))
    run(room.settled())
    assert "Now:" not in ctx.told[-1]


def test_cards_are_named_in_words_not_codes():
    """aisuka D219/D220 live 2026-12-24: «Кд уже лёг на Тип», «Th», «Kc» read out:
    she was told card codes. What she hears names the cards."""
    assert cards.card_words("Th") == "the ten of hearts"
    assert cards.card_words("Kc") == "the king of clubs"
    assert cards.card_words("6s") == "the six of spades"
    said = cards.describe_move("durak", {"action": "attack", "card": "Qd"})
    assert said == "attacked with the queen of diamonds" and "Qd" not in said
    assert cards.describe_move("durak", {"action": "defend", "card": "As"}).endswith("the ace of spades")


def test_her_own_attack_reads_as_hers():
    """CD15, live 2026-12-24: «Десятка пиковая, ну ты и давишь» about her own card."""
    assert cards.describe_move("durak", {"action": "attack", "card": "Ts"}) == "attacked with the ten of spades"
