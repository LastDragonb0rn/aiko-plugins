"""The checkers plugin: Eastern European draughts rules, her replies, the 3D board's state."""

import asyncio
import dataclasses
import importlib.util
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "server"


def _load():
    sys.path.insert(0, str(ROOT))
    try:
        spec = importlib.util.spec_from_file_location(
            "checkers_game",
            ROOT / "checkers_game" / "__init__.py",
            submodule_search_locations=[str(ROOT / "checkers_game")],
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["checkers_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


checkers = _load()
engine = sys.modules["checkers_game.engine"]
search = sys.modules["checkers_game.search"]
REAL_LEVELS = dict(search.LEVELS)


@pytest.fixture(autouse=True)
def _no_long_thinking(monkeypatch):
    """A short full look at every move: the tests do not wait for the deeper ones."""
    short = {k: dataclasses.replace(v, seconds=0.0, depth=4) for k, v in search.LEVELS.items()}
    monkeypatch.setattr(search, "LEVELS", short)
    # The one-time "restart her move after a reload" nudge is off by default in
    # tests, so only the test for it (D174b) exercises it.
    monkeypatch.setattr(checkers, "_resumed", True)


def play(text):
    return asyncio.run(checkers.move(text))


def start(*args):
    return asyncio.run(checkers.new_game(*args))


def test_the_board_restarts_her_move_after_a_reload():
    # A game read back with her to move (as after a plugin reload mid-think)
    # must not hang on "Thinking…": the first board request restarts it (D174b).
    checkers._state.update(
        board=engine.Board.start(), her_white=True, result="", moves=[], plan="", told=0, silent=0
    )
    checkers._telling.clear()
    checkers._resumed = False

    async def scenario():
        await checkers.app_call({"op": "state"})
        await checkers.settled()

    asyncio.run(scenario())
    assert any(m["by"] == "her" for m in checkers._state["moves"]), "she takes her turn after a reload"


def test_a_plain_reload_re_runs_register_and_still_restarts_her_move(monkeypatch, tmp_path):
    # A plain reload (install another plugin, /api/hub/reload) re-runs register() in
    # the SAME module, where _resumed was left True. register() must clear it so the
    # first poll after the reload re-kicks her owed move instead of hanging (D174b).
    page = tmp_path / "board.html"
    page.write_text("<p>board</p>", "utf-8")
    monkeypatch.setattr(checkers, "PAGE", page)
    monkeypatch.setattr(checkers, "_load_settings", lambda: None)
    monkeypatch.setattr(checkers, "_game_file", lambda: None)
    checkers._state.update(
        board=engine.Board.start(), her_white=True, result="", moves=[], plan="", told=0, silent=0
    )
    checkers._telling.clear()
    checkers._resumed = True  # as the previous life left it
    kept_ctx = checkers._ctx
    try:
        checkers.register(_Ctx())  # the reload

        async def scenario():
            await checkers.app_call({"op": "state"})
            await checkers.settled()

        asyncio.run(scenario())
        assert any(m["by"] == "her" for m in checkers._state["moves"]), "she moves after a plain reload"
    finally:
        checkers._ctx = kept_ctx
        checkers._state["board"] = None


def test_a_reload_keeps_the_live_board_and_does_not_read_the_saved_one(monkeypatch, tmp_path):
    # On a plain reload the live game is still in memory; _load_game() must keep it,
    # not replace the board with the saved copy, or an in-flight move is stranded (D174b).
    path = tmp_path / "game.json"
    saved = engine.Board.start()
    path.write_text(
        json.dumps(
            {
                "result": "the person won",
                "her_white": True,
                "moves": [],
                "plan": "",
                "told": 0,
                "silent": 0,
                "board": {"squares": saved.squares, "white_to_move": saved.white_to_move},
            }
        ),
        "utf-8",
    )
    monkeypatch.setattr(checkers, "_game_file", lambda: path)
    live = engine.Board.start()
    checkers._state.update(board=live, her_white=True, result="", moves=[], plan="", told=0, silent=0)

    checkers._load_game()

    assert checkers._state["board"] is live, "the live board is kept"
    assert checkers._state["result"] == "", "the saved game is not read over the live one"


sq = engine.square


def _board(pieces: dict[str, str], white_to_move: bool = True):
    board = engine.Board()
    for name, piece in pieces.items():
        board.squares[sq(name)] = piece
    board.white_to_move = white_to_move
    return board


def _texts(board):
    return sorted(m.text for m in board.legal_moves())


def _perft(board, depth):
    if depth == 0:
        return 1
    total = 0
    for move in board.legal_moves():
        after = board.copy()
        after.apply(move)
        total += _perft(after, depth - 1)
    return total


def test_move_generation_matches_the_known_counts():
    # Eastern European draughts from the start position: 7, 49, 302, 1469, 7482.
    assert [_perft(engine.Board.start(), d) for d in (1, 2, 3, 4, 5)] == [7, 49, 302, 1469, 7482]


def test_the_start_position_and_white_moving_first():
    board = engine.Board.start()
    assert board.white_to_move
    assert sum(1 for p in board.squares if p == "w") == 12
    assert sum(1 for p in board.squares if p == "b") == 12
    assert board.squares[sq("a1")] == "w" and board.squares[sq("h8")] == "b"
    assert all(engine.is_dark(i) for i, p in enumerate(board.squares) if p)


def test_taking_is_compulsory():
    board = _board({"c3": "w", "d4": "b", "g3": "w"})
    assert _texts(board) == ["c3:e5"]


def test_a_man_takes_backwards_too():
    board = _board({"e5": "w", "d4": "b"})
    assert _texts(board) == ["e5:c3"]


def test_a_capture_goes_on_to_its_end_and_any_line_may_be_chosen():
    # Two lines from c3: one takes two pieces, the other one; both are allowed
    # (Eastern European rules: no need to take the most), but each goes to its end.
    board = _board({"c3": "w", "d4": "b", "f6": "b", "b4": "b"})
    assert _texts(board) == ["c3:a5", "c3:e5:g7"]


def test_a_man_crowned_mid_capture_carries_on_as_a_king():
    # f6 takes e7 and lands on d8, the last row: a king now, it takes c7 along
    # the long d8-a5 line and may land on b6 or a5.
    board = _board({"f6": "w", "e7": "b", "c7": "b"})
    moves = {m.text: m for m in board.legal_moves()}
    assert sorted(moves) == ["f6:d8:a5", "f6:d8:b6"]
    move = moves["f6:d8:b6"]
    assert move.crowned and len(move.taken) == 2
    board.apply(move)
    assert board.squares[sq("b6")] == "W"
    assert board.squares[sq("e7")] == board.squares[sq("c7")] == ""


def test_a_king_flies_and_lands_anywhere_beyond_a_piece():
    board = _board({"a1": "W", "e5": "b"})
    assert _texts(board) == ["a1:f6", "a1:g7", "a1:h8"]


def test_a_king_must_land_where_the_capture_goes_on():
    # Taking c3 from a1, the king could land on d4 ... h8, but only from e5 can
    # it go on to take f4, so it must land there.
    board = _board({"a1": "W", "c3": "b", "f4": "b"})
    assert _texts(board) == ["a1:e5:g3", "a1:e5:h2"]


def test_no_piece_is_jumped_twice_and_taken_pieces_stay_till_the_end():
    # A king running round a ring of four pieces takes each once.
    board = _board({"d2": "W", "e3": "b", "e5": "b", "c5": "b", "c3": "b"})
    for move in board.legal_moves():
        assert len(set(move.taken)) == len(move.taken)
    longest = max(board.legal_moves(), key=lambda m: len(m.taken))
    assert len(longest.taken) == 4


def test_a_man_on_the_last_row_becomes_a_king():
    board = _board({"c7": "w", "a1": "b"})
    move = board.parse("c7-d8")
    assert move.crowned
    board.play(move)
    assert board.squares[sq("d8")] == "W"


def test_the_notation_people_say_is_understood():
    board = engine.Board.start()
    for said, text in (("c3-d4", "c3-d4"), ("f6 g5", "f6-g5"), ("g3 h4", "g3-h4")):
        move = board.parse(said)
        assert move is not None, said
        assert board.play(move) == text
    # Only a destination: understood when one move goes there.
    assert board.parse("e5").text == "d6-e5"
    assert board.parse("a7") is None
    assert board.parse("hello") is None


def test_no_moves_left_loses_and_repetition_draws():
    board = _board({"a1": "w", "b2": "b", "c3": "b"})
    assert board.legal_moves() == [] and board.outcome() == "no moves"
    board = _board({"a1": "W", "g1": "B"})
    board.seen[board._key()] = 1
    for text in ("a1-b2", "g1-h2", "b2-a1", "h2-g1") * 2:
        board.play(board.parse(text))
    assert board.outcome() == "draw"


def test_she_answers_every_move_and_refuses_an_illegal_one():
    checkers._rng.seed(1)
    started = start("black", "easy")
    assert started["your_move"] and started["you_play"] == "white"
    wrong = play("a1-b2")
    assert wrong["error"].startswith("not a legal move") and wrong["legal_moves"]
    rng = random.Random(2)
    for _ in range(20):
        board = checkers._state["board"]
        if checkers._state["result"]:
            break
        mine = rng.choice(board.legal_moves())
        reply = play(mine.text)
        assert "error" not in reply
        assert reply["your_move"] or reply["result"]


def test_an_illegal_move_says_taking_is_compulsory():
    start("white")
    checkers._state["board"] = _board({"c3": "w", "d4": "b", "g3": "w", "h8": "b"})
    wrong = play("g3-h4")
    assert "taking is compulsory" in wrong["error"] and wrong["legal_moves"] == "c3:e5"


def test_her_engine_takes_the_longer_line_when_it_is_better():
    # Black's c5 can take d4 alone, or b4 and then b2 (two pieces).
    board = _board({"d4": "w", "b4": "w", "b2": "w", "c5": "b", "h8": "b"}, False)
    assert sorted(m.text for m in board.legal_moves()) == ["c5:a3:c1", "c5:e3"]
    move = search.best_move(board, "normal", random.Random(0))
    assert len(move.taken) == 2


def test_she_wins_when_the_person_has_no_moves():
    start("white")
    checkers._state["board"] = _board({"a1": "w", "c3": "b", "b4": "b", "h8": "b"}, True)
    checkers._state["her_white"] = False
    # White's only man a1 can step to b2; then she takes it.
    reply = play("a1-b2")
    assert reply["your_move"] == "c3:a1" and reply["result"] == "she won"
    assert play("a1-b2")["error"] == "the game is over"


def test_the_board_app_shows_the_game_and_who_moved():
    checkers._rng.seed(2)
    state = asyncio.run(checkers.app_call({"op": "new", "person_plays": "white"}))
    assert state["squares"][sq("a1")] == "w" and state["squares"][sq("h8")] == "b"
    assert state["moves"] == [] and "c3-d4" in state["legal"] and state["must_take"] is False

    async def move_and_wait():
        first = await checkers.app_call({"op": "move", "uci": "c3-d4"})
        await checkers.settled()
        return first, await checkers.app_call({"op": "state"})

    first, state = asyncio.run(move_and_wait())
    # The board answers at once with the person's move; hers follows when she has chosen.
    assert len(first["moves"]) == 1 and first["legal"] == []
    assert state["moves"][0] == {"uci": "c3-d4", "san": "c3-d4", "by": "you"}
    assert state["moves"][1]["by"] == "her" and state["white_to_move"]
    bad = asyncio.run(checkers.app_call({"op": "move", "uci": "a1-h8"}))
    assert bad["error"].startswith("not a legal move") and len(bad["moves"]) == 2


def test_a_capture_and_a_crowning_are_marked_on_the_move():
    start("white")
    checkers._state["board"] = _board({"f6": "w", "e7": "b", "c7": "b", "a7": "b", "h2": "b"})
    play("f6:d8:b6")
    assert checkers._state["moves"][0] == {
        "uci": "f6:d8:b6", "san": "f6:d8:b6", "by": "you", "took": ["e7", "c7"], "crowned": True,
    }


def test_her_turn_offers_no_moves_to_the_person():
    start("black")
    state = asyncio.run(checkers.app_call({"op": "state"}))
    assert len(state["moves"]) == 1 and state["legal"]
    checkers._state["result"] = "draw"
    assert asyncio.run(checkers.app_call({"op": "state"}))["legal"] == []


def test_she_always_reacts_to_a_capture_or_a_new_king():
    quiet = random.Random(0)
    quiet.random = lambda: 0.99  # never chats about an ordinary move
    text, speak = checkers.board_news(
        [{"uci": "c3:e5:g3", "san": "c3:e5:g3", "by": "you", "took": ["d4", "f4"]}], "", quiet
    )
    assert speak and "The person took 2 of your pieces in one go" in text
    text, speak = checkers.board_news(
        [{"uci": "c7-d8", "san": "c7-d8", "by": "her", "crowned": True}], "", quiet
    )
    assert speak and text.startswith("On the 3D draughts board: You moved a piece, and the piece became a king.")
    _, speak = checkers.board_news([], "the person won", quiet)
    assert speak


def _coin(value):
    rng = random.Random(0)
    rng.random = lambda: value
    return rng


ORDINARY = [{"uci": "c3-d4", "san": "c3-d4", "by": "you"}, {"uci": "f6-g5", "san": "f6-g5", "by": "her"}]


def test_she_only_sometimes_talks_about_an_ordinary_move():
    assert checkers.board_news(ORDINARY, "", _coin(0.0))[1] is True
    text, speak = checkers.board_news(ORDINARY, "", _coin(0.99))
    assert speak is False and "no need to answer" in text
    # Never twice in a few moves, whatever the coin says.
    assert checkers.board_news(ORDINARY, "", _coin(0.0), silent=checkers.QUIET_MOVES - 1)[1] is False


def test_a_plan_or_an_exchange_is_no_reason_to_speak():
    """Case CK20 (owner, 2026-12-28: "on every move of hers she just talks without end"):
    1.5.2 made her recite her plan with every move, and speak of every capture."""
    exchange = [
        {"uci": "e5:g7", "san": "e5:g7", "by": "you", "took": ["f6"]},
        {"uci": "h8:f6", "san": "h8:f6", "by": "her", "took": ["g7"]},
    ]
    for moves in (ORDINARY, exchange):
        text, speak = checkers.board_news(moves, "", _coin(0.99), plan="Open the centre.")
        assert speak is False and "Open the centre." in text and "no need to answer" in text


def test_a_game_that_turned_is_worth_a_word_once():
    text, speak = checkers.board_news(ORDINARY, "", _coin(0.99), turn=-checkers.SWING, silent=checkers.REST_MOVES)
    assert speak and "turned their way" in text
    for turn, silent in ((checkers.SWING - 1, checkers.REST_MOVES), (checkers.SWING, checkers.REST_MOVES - 1)):
        assert checkers.board_news(ORDINARY, "", _coin(0.99), turn=turn, silent=silent)[1] is False
    # Winning by even more is no news.
    checkers._state["score"] = 900
    assert checkers._standing() == checkers.DECIDED


def test_in_a_whole_game_on_the_board_she_speaks_a_few_times(tmp_path, monkeypatch):
    """Case CK20: the moves of a real game on the board, her model always with a plan to tell."""
    spoken = []

    class Chatty:
        data_dir = tmp_path

        async def choose_move(self, game, position, moves, **kwargs):
            return {"move": moves[0], "plan": "Hold the centre."}

        async def publish(self, text, *, requires_reply, **kwargs):
            spoken.append(requires_reply)

    monkeypatch.setattr(checkers, "_ctx", Chatty())
    monkeypatch.setattr(checkers, "SHOW_S", {True: 0, False: 0})
    monkeypatch.setattr(checkers, "_rng", random.Random(5))

    async def run():
        await checkers.app_call({"op": "new", "person_plays": "white"})
        await checkers.settled()
        spoken.clear()
        for _ in range(16):
            if checkers._state["result"]:
                break
            best = search.sound_moves(checkers._state["board"], "hard")[0][0]
            await checkers.app_call({"op": "move", "uci": best.text})
            await checkers.settled()

    asyncio.run(run())
    assert len(spoken) >= 12
    assert sum(spoken) <= len(spoken) / 3


def test_the_board_remembers_animations_and_sound(tmp_path, monkeypatch):
    class Ctx:
        data_dir = tmp_path

    monkeypatch.setattr(checkers, "_ctx", Ctx())
    state = asyncio.run(checkers.app_call({"op": "settings", "walk": False, "sound": False}))
    assert state["walk"] is False and state["sound"] is False
    assert json.loads((tmp_path / "settings.json").read_text()) == {"walk": False, "sound": False, "bar": True}
    checkers._settings.update(walk=True, sound=True)
    checkers._load_settings()
    assert checkers._settings == {"walk": False, "sound": False, "bar": True}
    asyncio.run(checkers.app_call({"op": "settings", "walk": True, "sound": True}))


def test_a_game_outlives_a_plugin_update(tmp_path, monkeypatch):
    """Case M328: after an update (the plugin loaded again) the unfinished game goes on."""

    class Ctx:
        data_dir = tmp_path

    monkeypatch.setattr(checkers, "_ctx", Ctx())
    monkeypatch.setattr(checkers, "_state", dict(checkers._state))
    board = checkers.Board.start()
    checkers._start(board, "white", "hard")
    assert "error" not in checkers.person_move("c3-d4")
    before = (list(board.squares), board.white_to_move, list(checkers._state["moves"]))
    checkers._state.update(board=None, moves=[], level="normal")
    checkers._load_game()
    again = checkers._state["board"]
    assert again is not None
    assert (again.squares, again.white_to_move, checkers._state["moves"]) == before
    assert checkers._state["level"] == "hard"
    assert again.seen == board.seen


def test_her_board_lines_skip_the_directors_debounce(monkeypatch):
    sent = []

    class Ctx:
        async def publish(self, text, **kwargs):
            sent.append(kwargs)

    monkeypatch.setattr(checkers, "_ctx", Ctx())
    asyncio.run(checkers._tell_her("A piece taken.", speak=True))
    assert sent[0]["paced"] is True and sent[0]["requires_reply"] is True


def test_a_going_away_copy_stops_its_in_flight_move():
    # On an update the old copy keeps thinking while the new one loads; it must
    # cancel that move on unload so two copies cannot both play (D174b / CK23).
    async def scenario():
        async def forever():
            await asyncio.sleep(3600)

        task = asyncio.get_running_loop().create_task(forever())
        checkers._telling.add(task)
        checkers._on_unload()
        assert not checkers._telling, "it lets go of the in-flight move"
        await asyncio.sleep(0)
        assert task.cancelled(), "the move task is cancelled"

    asyncio.run(scenario())


def test_a_going_away_copy_drops_its_move_even_if_it_came_through(monkeypatch):
    # The unload cancel can be swallowed in the model's HTTP call, so the move
    # comes back anyway; the _gone flag must drop it before the board or the
    # disk is touched, so two copies never both play (D174b / CK23).
    board = engine.Board.start()
    checkers._state.update(board=board, her_white=True, result="", moves=[], plan="", told=0, silent=0)
    move = board.legal_moves()[0]

    async def choose(_b):
        return move, False, 50  # the model answered despite the cancel

    monkeypatch.setattr(checkers, "_choose", choose)
    checkers._gone = True
    try:
        played = asyncio.run(checkers._her_turn(board))
    finally:
        checkers._gone = False
    assert played == "", "the going-away copy makes no move"
    assert checkers._state["moves"] == [], "nothing is written"
    assert board.white_to_move is True, "the board is untouched"


def test_a_going_away_copy_writes_nothing_on_the_board_answer(monkeypatch):
    # Past _her_turn, _answer_on_board must also bail when the copy is going
    # away: else it saves a board without her move and tells her of a move that
    # never happened (D174b / CK23). Checking the board alone is not enough.
    board = engine.Board.start()
    checkers._state.update(
        board=board, her_white=True, result="",
        moves=[{"uci": "c3d4", "san": "c3-d4", "by": "you"}], plan="", told=0, silent=0,
    )
    saved, told = [], []
    monkeypatch.setattr(checkers, "_save_game", lambda: saved.append(1))

    async def tell(*_a, **_k):
        told.append(1)

    monkeypatch.setattr(checkers, "_tell_her", tell)

    async def choose(_b):
        return board.legal_moves()[0], False, 50  # the model answered despite the cancel

    monkeypatch.setattr(checkers, "_choose", choose)
    checkers._gone = True
    try:
        asyncio.run(checkers._answer_on_board(board, 0))
    finally:
        checkers._gone = False
    assert not saved, "nothing is written to disk"
    assert not told, "she is not told of a move that did not happen"


def test_the_built_board_page_ships_with_the_plugin():
    page = (ROOT / "checkers_game" / "board.html").read_text("utf-8")
    assert "/*BUNDLE*/" not in page and "aiko.call" in page.replace(" ", "")


class _Ctx:
    """Records what the plugin registers; `old` plays a Core before SDK 1.16."""

    def __init__(self, old=False):
        self.old = old
        self.apps = {}
        self.tools = []

    def __getattr__(self, name):
        return lambda *args, **kwargs: None

    def add_tool(self, tool):
        self.tools.append(tool.__name__)

    def add_app(self, app_id, title, page, call, **kwargs):
        if self.old and kwargs:
            raise TypeError("unexpected keyword argument 'places'")
        self.apps[app_id] = (title, kwargs.get("places"))


def test_every_place_she_can_point_at_is_marked_in_the_page():
    page = (ROOT.parent / "page" / "index.html").read_text("utf-8")
    for name, words in checkers.PLACES.items():
        assert f'data-aiko="{name}"' in page
        assert set(words) == {"en", "uk", "ru", "es", "ja"}


def test_the_board_registers_its_tools_and_app_also_on_an_older_core(monkeypatch, tmp_path):
    page = tmp_path / "board.html"
    page.write_text("<p>board</p>", "utf-8")
    monkeypatch.setattr(checkers, "PAGE", page)
    monkeypatch.setattr(checkers, "_load_settings", lambda: None)
    monkeypatch.setattr(checkers, "_load_game", lambda: None)
    new = _Ctx()
    checkers.register(new)
    assert new.tools == ["checkers_new_game", "checkers_move", "checkers_board", "checkers_resign", "checkers_situation"]
    assert new.apps == {"board": (checkers.TITLE, checkers.PLACES)}
    old = _Ctx(old=True)
    checkers.register(old)
    assert old.apps == {"board": (checkers.TITLE, None)}


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself; the engine is only the fallback (case D167).


class Brain:
    """A stand-in Core: `answers` are what her model says, in turn; None = her brain is out."""

    def __init__(self, tmp_path, answers):
        self.data_dir = tmp_path
        self.answers = list(answers)
        self.asked = []
        self.told = []

    async def choose_move(self, game, position, moves, *, plan="", difficulty=""):
        self.asked.append({"game": game, "position": position, "moves": moves, "plan": plan, "level": difficulty})
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def publish(self, text, **kwargs):
        self.told.append(text)


def test_her_own_model_chooses_her_move_and_keeps_a_plan(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "d6-c5", "plan": "Hold the long diagonal."}, {"move": "f8-e7", "plan": "Keep the flank."}])
    monkeypatch.setattr(checkers, "_ctx", brain)
    start("white", "hard")
    reply = play("c3-d4")
    assert reply["your_move"] == "d6-c5" and reply["your_plan"] == "Hold the long diagonal."
    assert "engine_moved" not in reply and "engine" not in checkers._state["moves"][-1]
    asked = brain.asked[0]
    assert asked["game"] == "draughts" and "d6-c5" in asked["moves"] and asked["level"].startswith("hard")
    assert "You play black" in asked["position"] and "Moves so far: c3-d4" in asked["position"]
    # The next move with a real choice: her plan comes back to her with it.
    board = checkers._state["board"] = engine.Board.start()
    play("g3-h4")
    assert board.history and brain.asked[1]["plan"] == "Hold the long diagonal."


def test_the_engine_moves_for_her_only_when_her_brain_is_out(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [None, RuntimeError("limit")])
    monkeypatch.setattr(checkers, "_ctx", brain)
    start("white")
    for said in ("c3-d4", "g3-h4"):
        checkers._start(engine.Board.start(), "white", "normal")
        reply = play(said)
        assert reply["your_move"] and "your brain" in reply["engine_moved"]
        assert checkers._state["moves"][-1]["engine"] is True


def test_an_older_core_without_her_move_call_still_plays(tmp_path, monkeypatch):
    class Old:
        data_dir = tmp_path

    monkeypatch.setattr(checkers, "_ctx", Old())
    start("white")
    assert play("c3-d4")["your_move"] and checkers._state["moves"][-1]["engine"] is True


def test_on_the_board_she_hears_her_plan_with_the_moves(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "f6-g5", "plan": "Trade on the flank."}])
    monkeypatch.setattr(checkers, "_ctx", brain)
    monkeypatch.setattr(checkers, "SHOW_S", {True: 0, False: 0})
    monkeypatch.setattr(checkers, "CHAT_CHANCE", 1.0)
    asyncio.run(checkers.app_call({"op": "new", "person_plays": "white"}))

    async def move(uci):
        await checkers.app_call({"op": "move", "uci": uci})
        await checkers.settled()

    asyncio.run(move("c3-d4"))
    assert "Your plan, as you chose your move: Trade on the flank." in brain.told[-1]


def test_a_move_she_chose_for_a_game_now_gone_is_dropped(monkeypatch):
    monkeypatch.setattr(checkers, "_ctx", None)
    start("white")
    old = checkers._state["board"]
    old.play(old.parse("c3-d4"))
    start("white")
    assert asyncio.run(checkers._her_turn(old)) == "" and checkers._state["moves"] == []


def test_the_plugin_asks_for_her_brain_to_play():
    toml = (ROOT.parent / "plugin.toml").read_text("utf-8")
    assert 'brain = ["play"]' in toml


# Roadmap 6.5 item 6 "She sees the whole game" (owner bug 2026-12-20: in Battleship she
# named a wrong number of his ships): every line she hears carries the count, and a tool
# answers "how am I doing?" from the real board.


class _Params:
    async def result_callback(self, value):
        self.value = value


def test_the_situation_matches_the_board_after_a_few_moves(monkeypatch):
    monkeypatch.setattr(checkers, "_ctx", None)
    checkers._rng.seed(3)
    start("white", "easy")
    rng = random.Random(4)
    for _ in range(6):
        board = checkers._state["board"]
        if checkers._state["result"]:
            break
        reply = play(rng.choice(board.legal_moves()).text)
    board = checkers._state["board"]
    left = board.count()
    text = reply["situation"]
    assert text == checkers.situation()
    assert "You play black, the person plays white." in text
    assert f"Your pieces: {left['b'] + left['B']} piece" in text
    assert f"The person's pieces: {left['w'] + left['W']} piece" in text
    gap = (left["b"] + 3 * left["B"]) - (left["w"] + 3 * left["W"])
    if gap > 0:
        assert "You are ahead by" in text
    elif gap < 0:
        assert "The person is ahead by" in text
    else:
        assert "Material is even" in text
    if not checkers._state["result"]:
        assert text.endswith(("The person's move.", "The person must take."))


def test_the_situation_is_told_from_her_side_whichever_colour_she_plays(monkeypatch):
    monkeypatch.setattr(checkers, "_ctx", None)
    start("black")  # she plays white and has moved
    checkers._state["board"] = _board({"c3": "w", "e3": "W", "d6": "b"}, False)
    text = checkers.situation()
    assert "You play white, the person plays black." in text
    assert "Your pieces: 2 pieces (1 king). The person's pieces: 1 piece (no kings)." in text
    assert "You are ahead by 3 men, counting a king as three men." in text
    assert text.endswith("The person's move.")
    start("white")
    checkers._state["board"] = _board({"c3": "w", "a7": "b", "c7": "b", "e7": "b"}, False)
    text = checkers.situation()
    assert "You play black" in text and "Your pieces: 3 pieces (no kings)." in text
    assert "You are ahead by 2 pieces." in text and text.endswith("Your move.")
    checkers._state["board"] = _board({"c3": "w", "d4": "b"}, False)
    assert checkers.situation().endswith("Your move. You must take.")
    checkers._state["result"] = "the person won"
    assert checkers.situation().endswith("The game is over: the person won.")


def test_every_board_line_she_hears_ends_with_the_count(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "f6-g5", "plan": "Trade on the flank."}])
    monkeypatch.setattr(checkers, "_ctx", brain)
    monkeypatch.setattr(checkers, "SHOW_S", {True: 0, False: 0})
    asyncio.run(checkers.app_call({"op": "new", "person_plays": "white"}))
    assert "Now: You play black, the person plays white. Your pieces: 12 pieces (no kings)." in brain.told[-1]

    async def move(uci):
        await checkers.app_call({"op": "move", "uci": uci})
        await checkers.settled()

    asyncio.run(move("c3-d4"))
    assert "Now: You play black" in brain.told[-1] and "Material is even." in brain.told[-1]
    told = brain.told[-1]
    ask = next(told.find(w) for w in (" Say it now", " React", " Just keep it in mind") if w in told)
    assert 0 < told.index("Now:") < ask


def test_her_situation_tool_answers_from_the_board(monkeypatch):
    monkeypatch.setattr(checkers, "_ctx", None)
    monkeypatch.setitem(checkers._state, "board", None)
    params = _Params()
    asyncio.run(checkers.checkers_situation(params))
    assert params.value == {"situation": "No game of draughts is going on."}
    start("white")
    asyncio.run(checkers.checkers_situation(params))
    assert "Your pieces: 12 pieces (no kings). The person's pieces: 12 pieces (no kings)." in params.value["situation"]


class _Recorder:
    """A Core that keeps game results (SDK 1.25)."""

    def __init__(self, data_dir):
        self.data_dir = data_dir
        self.games = []

    async def record_game(self, game, players):
        self.games.append((game, players))
        return len(self.games)

    async def publish(self, *args, **kwargs):
        pass


class _Ended:
    def __init__(self, outcome, white_to_move):
        self._outcome = outcome
        self.white_to_move = white_to_move
        self.history = []

    def outcome(self):
        return self._outcome


def _outcomes(recorder):
    return [{p["role"]: p["outcome"] for p in players} for _, players in recorder.games]


def test_a_finished_game_is_kept_for_ratings(monkeypatch, tmp_path):
    recorder = _Recorder(tmp_path)
    monkeypatch.setattr(checkers, "_ctx", recorder)
    monkeypatch.setattr(checkers, "_save_game", lambda: None, raising=False)

    async def run():
        # She plays black; white moved last and the side to move (black) is out.
        checkers._state.update(her_white=False, result="")
        checkers._finish(_Ended("no moves", white_to_move=False))
        checkers._state.update(result="")
        checkers._finish(_Ended("draw", white_to_move=True))
        await checkers.settled()

    asyncio.run(run())
    assert [game for game, _ in recorder.games] == ["Checkers", "Checkers"]
    assert _outcomes(recorder) == [{"owner": "win", "her": "loss"}, {"owner": "draw", "her": "draw"}]


def test_resigning_counts_as_her_win(monkeypatch, tmp_path):
    recorder = _Recorder(tmp_path)
    monkeypatch.setattr(checkers, "_ctx", recorder)
    monkeypatch.setattr(checkers, "_save_game", lambda: None, raising=False)
    got = []

    class Params:
        async def result_callback(self, value):
            got.append(value)

    async def run():
        await checkers.new_game("white")
        await checkers.checkers_resign(Params())
        await checkers.settled()

    asyncio.run(run())
    assert _outcomes(recorder) == [{"owner": "loss", "her": "win"}]


def test_an_older_core_without_ratings_keeps_the_game(monkeypatch):
    monkeypatch.setattr(checkers, "_ctx", None)
    checkers._state.update(result="she won")
    checkers._record_result("Checkers")  # nothing to call, nothing raised


def test_she_hears_the_score_against_the_owner_at_a_new_game(monkeypatch, tmp_path):
    class Scored(_Recorder):
        async def game_score(self, game):
            assert game == "Checkers"
            return {"owner": 2, "her": 5, "draws": 1}

    monkeypatch.setattr(checkers, "_ctx", Scored(tmp_path))
    monkeypatch.setattr(checkers, "_save_game", lambda: None, raising=False)

    async def run():
        got = await checkers.new_game("white")
        await checkers.settled()
        return got

    got = asyncio.run(run())
    assert got["score"].endswith("you won 5, they won 2, draws: 1.")
    monkeypatch.setattr(checkers, "_ctx", _Recorder(tmp_path))
    assert "score" not in asyncio.run(checkers.new_game("white"))


def test_the_board_names_the_active_character_and_keeps_the_bar_switch(tmp_path, monkeypatch):
    """The chess 2.0 look (roadmap 6.3.24): the row beside the board says who plays, and «Who is winning» is kept."""

    class Ctx:
        data_dir = tmp_path

    monkeypatch.setattr(checkers, "_ctx", Ctx())
    sender = {"companion": {"name": "Jarvis", "gender": "male", "body": False}}
    state = asyncio.run(checkers.app_call({"op": "state", "from": sender}))
    assert state["her_name"] == "Jarvis" and state["bar"] is True
    assert asyncio.run(checkers.app_call({"op": "state"}))["her_name"] == ""
    off = asyncio.run(checkers.app_call({"op": "settings", "bar": False}))
    assert off["bar"] is False
    asyncio.run(checkers.app_call({"op": "settings", "bar": True}))


def test_she_is_told_not_to_guess_the_persons_gender():
    """Case CK15."""
    text, _ = checkers.board_news([{"uci": "c3-d4", "san": "c3-d4", "by": "you"}], "")
    assert "man or a woman" in text and "«сдаёшься»" in text


def test_a_remark_is_told_early_enough_to_land_with_the_move():
    """D166/D167 live 2026-12-24: her line came 6-8 s after the move."""
    assert checkers.news_delay(walk=True, speak=True) <= checkers.SHOW_S[True] - checkers.LEAD_S
    assert checkers.news_delay(walk=True, speak=False) == checkers.SHOW_S[True]
    assert checkers.news_delay(walk=False, speak=True) == 0.0


# -- she gives nothing away (owner, 2026-12-28: "so that she does not throw her pieces away"), case CK19 --


def _random_position(rng):
    board = engine.Board()
    dark = [s for s in range(64) if engine.is_dark(s)]
    for s in rng.sample(dark, rng.randint(3, 14)):
        piece = rng.choice("wwbbWB")
        board.squares[s] = piece.upper() if (piece == "w" and s > 55) or (piece == "b" and s < 8) else piece
    board.white_to_move = rng.random() < 0.5
    return board


def test_the_search_plays_by_the_same_rules_as_the_board():
    """Two move generators: the fast one on masks must agree with the readable one."""
    rng = random.Random(7)
    for i in range(150):
        board = _random_position(rng) if i % 2 else engine.Board.start()
        for _ in range(12):
            legal = board.legal_moves()
            assert set(search.moves_of(search.position_of(board))) == {search._step_of(m) for m in legal}
            if not legal:
                break
            move = rng.choice(legal)
            then = search.after(search.position_of(board), search._step_of(move))
            board.apply(move)
            assert then == search.position_of(board)


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_a_move_that_gives_a_piece_away_is_not_offered(level):
    # Black's f6-e5 and f6-g5 both walk into a man that takes for nothing; h8-g7 is sound.
    board = _board({"d4": "w", "h4": "w", "c1": "w", "g1": "w", "f6": "b", "h8": "b", "a7": "b", "b8": "b"}, False)
    legal, offered = _texts(board), [m.text for m, _ in search.sound_moves(board, level)]
    assert {"f6-e5", "f6-g5"} <= set(legal)
    assert offered and not {"f6-e5", "f6-g5"} & set(offered)


# The owner's game, 2026-12-28, level normal, her model choosing from every legal move:
# a man and two pieces ahead after four moves, she lost 0:4.
OWNER_GAME = (
    "c3-d4 d6-c5 e3-f4 c5:e3:g5 d2-e3 g5-h4 a3-b4 h6-g5 b4-a5 c7-d6 a5:c7:e5 f6:d4 e3:c5 b8-c7 "
    "g3-f4 g5:e3 f2:d4 a7-b6 c5:a7 c7-b6 a7:c5 d8-c7"
).split()


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_the_blunders_of_the_owners_game_are_not_offered_again(level, monkeypatch):
    # As deep as the plugin always looks, whatever the time.
    monkeypatch.setattr(search, "LEVELS", {k: dataclasses.replace(v, seconds=0.0) for k, v in REAL_LEVELS.items()})
    board = engine.Board.start()
    lost = {9: "c7-d6", 17: "a7-b6"}
    for i, text in enumerate(OWNER_GAME):
        if i in lost:
            offered = [m.text for m, _ in search.sound_moves(board, level)]
            assert text == lost[i] and offered and text not in offered
        board.play(board.parse(text))


def test_a_sacrifice_that_wins_more_is_found():
    # White gives a man on c7 and gets more back.
    pieces = {"b4": "w", "b6": "w", "a7": "w", "g5": "w", "f2": "b", "e3": "b", "h4": "b", "g7": "b"}
    move, score = search.sound_moves(_board(pieces), "hard")[0]
    assert move.text == "b6-c7" and score > search.MAN


def test_she_chooses_among_several_sound_moves_not_one():
    """Owner, 2026-12-19: she plays herself. The search only drops the blunders."""
    board = engine.Board.start()
    board.play(board.parse("c3-d4"))
    for level, least in (("easy", 4), ("normal", 4), ("hard", 3)):
        assert len(search.sound_moves(board, level)) >= least


def test_a_blunder_she_names_anyway_is_not_played(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "f6-e5", "plan": "Attack."}])
    monkeypatch.setattr(checkers, "_ctx", brain)
    start("white")
    board = checkers._state["board"] = _board(
        {"d4": "w", "h4": "w", "c1": "w", "g1": "w", "f6": "b", "h8": "b", "a7": "b", "b8": "b"}, False
    )
    asyncio.run(checkers._her_turn(board))
    assert checkers._state["moves"][-1]["san"] not in ("f6-e5", "f6-g5")


def test_her_only_sound_move_is_played_without_asking(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [])
    monkeypatch.setattr(checkers, "_ctx", brain)
    start("white")
    board = checkers._state["board"] = _board({"d4": "w", "a1": "w", "c5": "b", "h8": "b"}, False)
    asyncio.run(checkers._her_turn(board))
    assert checkers._state["moves"][-1]["san"] == "c5:e3" and brain.asked == []


def test_picking_any_offered_move_never_loses_to_a_greedy_player():
    """A model that cannot count is as good as chance; chance among sound moves must do."""
    rng = random.Random(3)
    board = engine.Board.start()
    for _ in range(120):
        if board.outcome():
            break
        if board.white_to_move:  # the person: takes the most, else anything
            board.play(max(board.legal_moves(), key=lambda m: (len(m.taken), rng.random())))
        else:
            board.play(rng.choice(search.sound_moves(board, "easy"))[0])
    left = board.count()
    assert left["b"] + 3 * left["B"] > left["w"] + 3 * left["W"]


def test_the_tile_speaks_the_apps_languages(monkeypatch):
    """aisuka D311: the tile said «her move» in every language."""
    monkeypatch.setattr(checkers, "_ctx", None)
    start("white")
    tile = asyncio.run(checkers.checkers_tile())
    assert tile["value"] in ("your move", "opponent's move")
    assert tile["words"]["uk"]["value"] in ("ваш хід", "хід суперника")
    for result, key in (("she won (the person resigned)", "lost"), ("the person won", "won"), ("draw", "draw")):
        checkers._state["result"] = result
        tile = asyncio.run(checkers.checkers_tile())
        assert tile["words"]["ru"]["value"] == checkers._TILE_WORDS["ru"][key]
    checkers._state["result"] = None


def test_the_person_can_resign_on_the_board(tmp_path, monkeypatch):
    """Owner, 2026-12-28: only her voice tool could end a game; the board had no such button."""
    told, games = [], []

    class Core:
        data_dir = tmp_path

        async def publish(self, text, **kwargs):
            told.append(text)

        async def choose_move(self, game, position, moves, **kwargs):
            # The person gives up while she is still thinking.
            state = await checkers.app_call({"op": "resign"})
            assert state["result"] == checkers.RESIGNED and state["legal"] == []
            return {"move": moves[0], "plan": "Win."}

        async def record_game(self, game, players):
            games.append({p["role"]: p["outcome"] for p in players})

    monkeypatch.setattr(checkers, "_ctx", Core())
    monkeypatch.setattr(checkers, "SHOW_S", {True: 0, False: 0})

    async def run():
        await checkers.app_call({"op": "new", "person_plays": "white"})
        await checkers.settled()
        told.clear()
        await checkers.app_call({"op": "move", "uci": "c3-d4"})
        await checkers.settled()
        return await checkers.app_call({"op": "resign"})  # a second tap changes nothing

    state = asyncio.run(run())
    assert state["result"] == checkers.RESIGNED and len(state["moves"]) == 1
    assert len(told) == 1 and "gives up the game now. You play black and win." in told[0]
    # Live check 2026-12-29: she thanked for the game and never said who won.
    assert "that they give up and the game is yours" in told[0] and "«сдаёшься»" in told[0] and "nothing about pieces" in told[0]
    assert games == [{"owner": "loss", "her": "win"}]


def test_she_hears_of_the_moves_without_squares():
    """The owner's game, 2026-12-28: «Беру f6 на d4» named the square her own man had left."""
    moves = [
        {"uci": "a5:c7:e5", "san": "a5:c7:e5", "by": "you", "took": ["b6", "d6"]},
        {"uci": "f6:d4", "san": "f6:d4", "by": "her", "took": ["e5"]},
    ]
    text, _ = checkers.board_news(moves, "", _coin(0.99), now=checkers.situation(engine.Board.start()))
    assert not engine.re.search(r"[a-h][1-8]", text)
    assert "The person took 2 of your pieces in one go. You took one of the person's pieces." in text


def test_a_forced_move_carries_no_old_plan(tmp_path, monkeypatch):
    """The same game: she explained a compulsory capture by the plan of the move before."""
    brain = Brain(tmp_path, [])
    monkeypatch.setattr(checkers, "_ctx", brain)
    monkeypatch.setattr(checkers, "SHOW_S", {True: 0, False: 0})
    start("white")
    board = checkers._state["board"] = _board({"d4": "w", "a1": "w", "c5": "b", "h8": "b"}, False)
    checkers._state.update(plan="Hold the back row.", plan_fits=True)
    asyncio.run(checkers._answer_on_board(board, 0))
    assert "Hold the back row." not in brain.told[-1] and "your_plan" not in checkers._mine()


def test_no_ready_line_is_put_into_her_mouth():
    """The same game: «интересно, что у тебя на уме», an example in the ask, was said six times."""
    assert "на уме" not in checkers.NO_GENDER
    # An example of what not to say was said back too (live check 2026-12-29).
    assert "задумала" not in checkers.NO_GENDER and "present or the future tense" in checkers.NO_GENDER
