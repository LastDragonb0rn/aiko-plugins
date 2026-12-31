"""The chess plugin: a legal game by voice, her replies, the end of a game."""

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
            "chess_game",
            ROOT / "chess_game" / "__init__.py",
            submodule_search_locations=[str(ROOT / "chess_game")],
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules["chess_game"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(ROOT))


chess = _load()
engine = sys.modules["chess_game.engine"]


@pytest.fixture(autouse=True)
def _no_long_thinking(monkeypatch):
    """The shortest full look at every move: the tests do not wait for the deeper ones."""
    monkeypatch.setattr(
        engine, "LEVELS", {k: dataclasses.replace(v, seconds=0.0) for k, v in engine.LEVELS.items()}
    )
    # The one-time "restart her move after a reload" nudge is off by default in
    # tests, so only the test for it (D174b) exercises it.
    monkeypatch.setattr(chess, "_resumed", True)


def play(text):
    return asyncio.run(chess.move(text))


def start(*args):
    return asyncio.run(chess.new_game(*args))


def _perft(board, depth):
    if depth == 0:
        return 1
    total = 0
    for move in board.legal_moves():
        after = board.copy()
        after._apply(move)
        total += _perft(after, depth - 1)
    return total


def test_move_generation_matches_the_known_counts():
    assert [_perft(engine.Board.start(), d) for d in (1, 2, 3)] == [20, 400, 8902]


def test_the_notation_people_say_is_understood():
    board = engine.Board.start()
    for said, san in (
        ("e4", "e4"),
        ("e7e5", "e5"),
        ("Nf3", "Nf3"),
        ("Nc6", "Nc6"),
        ("Bb5", "Bb5"),
        ("a6", "a6"),
        ("0-0", "O-O"),
    ):
        move = board.parse(said)
        assert move is not None, said
        assert board.play(move) == san
    assert board.parse("Ke3") is None


def test_scholars_mate_ends_the_game_with_the_person_winning():
    start("white")
    board = chess._state["board"]
    chess._state["her_white"] = (
        True  # take her out of the way: replay both sides by hand
    )
    for said in ("e4", "e5", "Bc4", "Nc6", "Qh5", "Nf6"):
        board.play(board.parse(said))
    chess._state["her_white"] = False
    result = play("Qxf7")
    assert result["person_move"] == "Qxf7#"
    assert result["your_move"] == "" and result["result"] == "the person won"
    assert play("a3")["error"] == "the game is over"


def test_she_answers_every_move_and_refuses_an_illegal_one():
    chess._rng.seed(1)
    started = start("black", "easy")
    assert started["your_move"] and started["you_play"] == "white"
    assert started["the_person_plays"] == "black"
    wrong = play("e2e4")
    assert (
        wrong["error"].startswith("not a legal move")
        and "e5" in wrong["legal_moves"].split()
    )
    rng = random.Random(2)
    for _ in range(10):
        board = chess._state["board"]
        if chess._state["result"]:
            break
        mine = rng.choice(board.legal_moves())
        reply = play(mine.uci)
        assert "error" not in reply
        assert reply["your_move"] or reply["result"]


def test_her_engine_takes_a_free_queen():
    board = engine.Board.start()
    for said in ("e4", "d5", "Qg4"):
        board.play(board.parse(said))
    # Black to move; nothing guards the white queen on g4 from the bishop.
    for level in engine.LEVELS:
        assert board.san(engine.best_move(board, level, random.Random(0))) == "Bxg4"


def test_the_board_app_shows_the_game_and_who_moved():
    import asyncio

    chess._rng.seed(2)
    state = asyncio.run(chess.app_call({"op": "new", "person_plays": "white"}))
    assert state["squares"][4] == "K" and state["squares"][60] == "k"
    assert state["moves"] == [] and "e2e4" in state["legal"]

    async def move_and_wait():
        first = await chess.app_call({"op": "move", "uci": "e2e4"})
        await chess.settled()
        return first, await chess.app_call({"op": "state"})

    first, state = asyncio.run(move_and_wait())
    # The board answers at once with the person's move; hers follows when she has chosen.
    assert (
        first["moves"] == [{"uci": "e2e4", "san": "e4", "by": "you"}]
        and first["legal"] == []
    )
    assert state["moves"][0] == {"uci": "e2e4", "san": "e4", "by": "you"}
    assert state["moves"][1]["by"] == "her" and state["white_to_move"]
    bad = asyncio.run(chess.app_call({"op": "move", "uci": "e4e6"}))
    assert bad["error"].startswith("not a legal move") and len(bad["moves"]) == 2


def test_a_voice_move_shows_on_the_board_too():
    import asyncio

    start("white")
    play("d4")
    state = asyncio.run(chess.app_call({"op": "state"}))
    assert [m["by"] for m in state["moves"]] == ["you", "her"]
    assert state["squares"][27] == "P"


def test_her_turn_offers_no_moves_to_the_person():
    import asyncio

    start("black")
    state = asyncio.run(chess.app_call({"op": "state"}))
    assert len(state["moves"]) == 1 and state["legal"]
    chess._state["result"] = "draw"
    assert asyncio.run(chess.app_call({"op": "state"}))["legal"] == []


def test_the_board_restarts_her_move_after_a_reload():
    # A game read back with her to move (as after a plugin reload mid-think)
    # must not hang on "Thinking…": the first board request restarts it (D174b).
    chess._state.update(
        board=engine.Board.start(), her_white=True, result="", moves=[], plan="", told=None, silent=0
    )
    chess._telling.clear()
    chess._resumed = False

    async def scenario():
        state = await chess.app_call({"op": "state"})
        await chess.settled()
        return state

    asyncio.run(scenario())
    assert any(m["by"] == "her" for m in chess._state["moves"]), "she takes her turn after a reload"


def test_a_plain_reload_re_runs_register_and_still_restarts_her_move(monkeypatch, tmp_path):
    # A plain reload (install another plugin, /api/hub/reload) re-runs register() in
    # the SAME module, where _resumed was left True. register() must clear it so the
    # first poll after the reload re-kicks her owed move instead of hanging (D174b).
    page = tmp_path / "board.html"
    page.write_text("<p>board</p>", "utf-8")
    monkeypatch.setattr(chess, "PAGE", page)
    monkeypatch.setattr(chess, "_load_settings", lambda: None)
    monkeypatch.setattr(chess, "_game_file", lambda: None)
    chess._state.update(
        board=engine.Board.start(), her_white=True, result="", moves=[], plan="", told=None, silent=0
    )
    chess._telling.clear()
    chess._resumed = True  # as the previous life left it
    kept_ctx = chess._ctx
    try:
        chess.register(_Ctx())  # the reload

        async def scenario():
            await chess.app_call({"op": "state"})
            await chess.settled()

        asyncio.run(scenario())
        assert any(m["by"] == "her" for m in chess._state["moves"]), "she moves after a plain reload"
    finally:
        chess._ctx = kept_ctx
        chess._state["board"] = None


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
                "told": None,
                "silent": 0,
                "board": {
                    "squares": saved.squares,
                    "white_to_move": saved.white_to_move,
                    "castling": saved.castling,
                    "en_passant": saved.en_passant,
                    "history": saved.history,
                },
            }
        ),
        "utf-8",
    )
    monkeypatch.setattr(chess, "_game_file", lambda: path)
    live = engine.Board.start()
    chess._state.update(board=live, her_white=True, result="", moves=[], plan="", told=None, silent=0)

    chess._load_game()

    assert chess._state["board"] is live, "the live board is kept"
    assert chess._state["result"] == "", "the saved game is not read over the live one"


def test_a_going_away_copy_stops_its_in_flight_move():
    # On an update the old copy keeps thinking while the new one loads; it must
    # cancel that move on unload so two copies cannot both play (D174b / CH27).
    async def scenario():
        async def forever():
            await asyncio.sleep(3600)

        task = asyncio.get_running_loop().create_task(forever())
        chess._telling.add(task)
        chess._on_unload()
        assert not chess._telling, "it lets go of the in-flight move"
        await asyncio.sleep(0)
        assert task.cancelled(), "the move task is cancelled"

    asyncio.run(scenario())


def test_a_going_away_copy_drops_its_move_even_if_it_came_through(monkeypatch):
    # The unload cancel can be swallowed in the model's HTTP call, so the move
    # comes back anyway; the _gone flag must drop it before the board or the
    # disk is touched, so two copies never both play (D174b / CH27).
    board = engine.Board.start()
    chess._state.update(board=board, her_white=True, result="", moves=[], plan="", told=None, silent=0)
    move = board.legal_moves()[0]

    async def choose(_b):
        return move, False  # the model answered despite the cancel

    monkeypatch.setattr(chess, "_choose", choose)
    chess._gone = True
    try:
        played = asyncio.run(chess._her_turn(board))
    finally:
        chess._gone = False
    assert played == "", "the going-away copy makes no move"
    assert chess._state["moves"] == [], "nothing is written"
    assert board.white_to_move is True, "the board is untouched"


def test_a_going_away_copy_writes_nothing_on_the_board_answer(monkeypatch):
    # Past _her_turn, _answer_on_board must also bail when the copy is going
    # away: else it saves a board without her move and tells her of a move that
    # never happened (D174b / CH27). Checking the board alone is not enough.
    board = engine.Board.start()
    chess._state.update(
        board=board, her_white=True, result="",
        moves=[{"uci": "e2e4", "san": "e4", "by": "you"}], plan="", told=None, silent=0,
    )
    saved, told = [], []
    monkeypatch.setattr(chess, "_save_game", lambda: saved.append(1))

    async def tell(*_a, **_k):
        told.append(1)

    monkeypatch.setattr(chess, "_tell_her", tell)

    async def choose(_b):
        return board.legal_moves()[0], False  # the model answered despite the cancel

    monkeypatch.setattr(chess, "_choose", choose)
    chess._gone = True
    try:
        asyncio.run(chess._answer_on_board(board, 0, None))
    finally:
        chess._gone = False
    assert not saved, "nothing is written to disk"
    assert not told, "she is not told of a move that did not happen"


def test_the_built_board_page_ships_with_the_plugin():
    page = (ROOT / "chess_game" / "board.html").read_text("utf-8")
    assert "/*BUNDLE*/" not in page and "aiko.call" in page.replace(" ", "")


def test_she_always_reacts_to_a_queen_taken_a_new_queen_or_the_end():
    text, speak = chess.board_news([{"uci": "d1h5", "san": "Qxh5", "by": "you", "took": "Q"}], "", _quiet())
    assert speak and "took your queen" in text
    text, speak = chess.board_news([{"uci": "a7a8q", "san": "a8=Q", "by": "her"}], "", _quiet())
    assert speak and text.startswith("On the 3D chess board: You")
    _, speak = chess.board_news([], "the person won", _quiet())
    assert speak


def test_she_only_sometimes_talks_about_an_ordinary_move():
    import random

    ordinary = [
        {"uci": "e2e4", "san": "e4", "by": "you"},
        {"uci": "e7e5", "san": "e5", "by": "her"},
    ]
    always = random.Random(0)
    always.random = lambda: 0.0
    never = random.Random(0)
    never.random = lambda: 0.99
    assert chess.board_news(ordinary, "", always)[1] is True
    text, speak = chess.board_news(ordinary, "", never)
    assert speak is False and "no need to answer" in text
    # Never twice in a few moves, whatever the coin says.
    assert chess.board_news(ordinary, "", always, silent=chess.QUIET_MOVES - 1)[1] is False


def test_the_board_remembers_walking_on_or_off(tmp_path, monkeypatch):
    import asyncio

    class Ctx:
        data_dir = tmp_path

    monkeypatch.setattr(chess, "_ctx", Ctx())
    state = asyncio.run(chess.app_call({"op": "settings", "walk": False}))
    assert state["walk"] is False
    assert json.loads((tmp_path / "settings.json").read_text())["walk"] is False
    chess._settings["walk"] = True
    chess._load_settings()
    assert chess._settings["walk"] is False
    asyncio.run(chess.app_call({"op": "settings", "walk": True}))


def test_a_capture_is_marked_on_the_move():
    start("white")
    board = chess._state["board"]
    chess._state["her_white"] = True
    board.play(board.parse("e4"))
    board.play(board.parse("d5"))
    chess._state["her_white"] = False
    play("exd5")
    assert chess._state["moves"][0] == {
        "uci": "e4d5",
        "san": "exd5",
        "by": "you",
        "took": "P",
    }


def test_her_board_lines_skip_the_directors_debounce(monkeypatch):
    """NZ, 2026-12-12: she said nothing about the board. The Director's
    30-second debounce dropped most chess lines; the board picks its own
    moments, so it publishes them paced (SDK 1.9)."""
    import asyncio

    sent = []

    class Ctx:
        async def publish(self, text, **kwargs):
            sent.append(kwargs)

    monkeypatch.setattr(chess, "_ctx", Ctx())
    asyncio.run(chess._tell_her("Check.", speak=True))
    assert sent[0]["paced"] is True and sent[0]["requires_reply"] is True


def test_an_older_core_without_paced_still_hears_the_board(monkeypatch):
    import asyncio

    sent = []

    class Ctx:
        async def publish(self, text, *, kind, ttl_s, requires_reply):
            sent.append(text)

    monkeypatch.setattr(chess, "_ctx", Ctx())
    asyncio.run(chess._tell_her("Check.", speak=True))
    assert sent == ["Check."]


def test_the_board_remembers_sound_on_or_off(tmp_path, monkeypatch):
    """NZ, 2026-12-12: pieces knock on the board and break apart with a sound;
    the sound has its own switch, kept like the animations switch."""
    import asyncio

    class Ctx:
        data_dir = tmp_path

    monkeypatch.setattr(chess, "_ctx", Ctx())
    assert asyncio.run(chess.app_call({"op": "state"}))["sound"] is True
    state = asyncio.run(chess.app_call({"op": "settings", "sound": False}))
    assert state["sound"] is False and state["walk"] is True
    chess._settings["sound"] = True
    chess._load_settings()
    assert chess._settings["sound"] is False
    asyncio.run(chess.app_call({"op": "settings", "sound": True}))


def test_a_plan_a_check_or_an_exchange_is_no_reason_to_speak():
    """Case CH24 (owner, 2026-12-28: "on every move of hers she just talks without end").
    On 2026-12-12 he heard three quiet moves in a row pass in silence and wanted
    more; a remark on every capture and her plan with every move were too much."""
    for moves in (
        [{"uci": "e4d5", "san": "exd5", "by": "you", "took": "P"}, {"uci": "d8d5", "san": "Qxd5", "by": "her", "took": "P"}],
        [{"uci": "f1b5", "san": "Bb5+", "by": "you"}],
    ):
        text, speak = chess.board_news(moves, "", _quiet(), plan="Open the centre.")
        assert speak is False and "Open the centre." in text and "no need to answer" in text


class _Ctx:
    """Records what the plugin registers; `old` plays a Core before SDK 1.16."""

    def __init__(self, old=False):
        self.old = old
        self.apps = {}

    def __getattr__(self, name):
        return lambda *args, **kwargs: None

    def add_app(self, app_id, title, page, call, **kwargs):
        if self.old and kwargs:
            raise TypeError("unexpected keyword argument 'places'")
        self.apps[app_id] = kwargs.get("places")


def test_every_place_she_can_point_at_is_marked_in_the_page():
    page = (ROOT.parent / "page" / "index.html").read_text("utf-8")
    for name, words in chess.PLACES.items():
        assert f'data-aiko="{name}"' in page
        assert set(words) == {"en", "uk", "ru", "es", "ja"}


def test_the_board_offers_its_places_and_still_loads_on_an_older_core(
    monkeypatch, tmp_path
):
    page = tmp_path / "board.html"
    page.write_text("<p>board</p>", "utf-8")
    monkeypatch.setattr(chess, "PAGE", page)
    monkeypatch.setattr(chess, "_load_settings", lambda: None)
    new = _Ctx()
    chess.register(new)
    assert new.apps == {"board": chess.PLACES}
    old = _Ctx(old=True)
    chess.register(old)
    assert old.apps == {"board": None}


SQUARE = __import__("re").compile(r"\b[a-h][1-8]\b", __import__("re").IGNORECASE)


def _quiet():
    rng = random.Random(0)
    rng.random = lambda: 0.99
    return rng


def _position(person_plays: str, sans: list[str]) -> None:
    """A game where the person plays `person_plays`, after `sans`, the person to move."""
    start(person_plays)
    board = engine.Board.start()
    for san in sans:
        board.play(board.parse(san))
    chess._state.update(board=board, moves=[], result="")


def test_she_is_told_whose_piece_was_taken_when_the_person_plays_white():
    """NZ, 2026-12-18: "I took her knight, she thinks I gave my knight away".
    "The person played Nxe5, taking a knight" did not say whose knight it was."""
    _position("white", ["e4", "e5", "Nf3", "Nc6", "Nc3", "Nd4"])
    play("Nxd4")
    text, _ = chess.board_news(chess._state["moves"], "", _quiet())
    assert text.startswith(
        "On the 3D chess board: The person took your knight with their knight."
    )
    text, _ = chess.board_news(
        [{"uci": "d8h4", "san": "Qxh4", "by": "her", "took": "B"}], "", _quiet()
    )
    assert "You took the person's bishop with your queen." in text


def test_she_is_told_whose_piece_was_taken_when_the_person_plays_black():
    _position("black", ["e4", "d5", "Nc3"])
    play("dxe4")
    text, _ = chess.board_news(chess._state["moves"], "", _quiet())
    assert text.startswith(
        "On the 3D chess board: The person took your pawn with their pawn."
    )
    text, _ = chess.board_news(
        [{"uci": "c4f7", "san": "Bxf7+", "by": "her", "took": "P"}], "", _quiet()
    )
    assert "You took the person's pawn with your bishop - check." in text


def test_no_square_names_reach_her():
    """NZ, 2026-12-18: "she must not say coordinates like H6". She is told
    what happened in pieces, never in squares, and asked not to name them."""
    moves = [
        {"uci": "g1f3", "san": "Nf3", "by": "you"},
        {"uci": "c8h3", "san": "Bxh3", "by": "her", "took": "P"},
        {"uci": "e1g1", "san": "O-O", "by": "you"},
        {"uci": "e8c8", "san": "O-O-O", "by": "her"},
        {"uci": "a7a8q", "san": "a8=Q+", "by": "you"},
        {"uci": "d8d1", "san": "Rxd1#", "by": "her", "took": "Q"},
    ]
    text, _ = chess.board_news(moves, "she won", _quiet())
    body = text.split("never name a square")[0]
    assert not SQUARE.findall(body), body
    assert "The person moved their knight." in text
    assert "The person castled kingside." in text
    assert "You castled queenside." in text
    assert (
        "The person moved a pawn to the last rank, and it became a queen - check."
        in text
    )
    assert "You took the person's queen with your rook - checkmate." in text
    assert "The game is over: you won." in text
    assert "never name a square" in text


def test_the_voice_tools_ask_her_not_to_name_squares():
    assert "never name a square" in chess.chess_move.__doc__
    start("white")
    done = play("e4")
    assert done["person_move_words"] == "The person moved a pawn."
    assert done["your_move_words"].startswith("You ")
    assert not SQUARE.findall(done["your_move_words"])
    assert "never name a square" in done["note"]


def test_an_en_passant_capture_is_marked_on_the_move():
    start("white")
    board = chess._state["board"]
    chess._state["her_white"] = True
    for san in ("e4", "a6", "e5", "d5"):
        board.play(board.parse(san))
    chess._state["her_white"] = False
    chess._state["moves"] = []
    play("exd6")
    assert chess._state["moves"][0]["took"] == "P"


# ---- who is winning (the bar beside the board, roadmap 6.5.4) -------------------------


def _board_from(placement, white_to_move=True):
    board = engine.Board()
    for name, piece in placement.items():
        board.squares[engine.square(name)] = piece
    board.white_to_move = white_to_move
    board.castling = ""
    return board


def test_the_bar_is_even_at_the_start_and_leans_to_the_side_with_more():
    assert 45 <= engine.white_share(engine.Board.start()) <= 55
    queen_up = _board_from({"e1": "K", "e8": "k", "d1": "Q", "a2": "P", "h7": "p"})
    assert engine.white_share(queen_up) >= 90
    assert engine.white_share(_board_from({"e1": "K", "e8": "k", "d8": "q"})) <= 10


def test_the_bar_is_full_on_mate_and_half_on_stalemate():
    # Fool's mate: white is mated.
    board = engine.Board.start()
    for san in ("f3", "e5", "g4", "Qh4#"):
        board.play(board.parse(san))
    assert engine.white_share(board) == 0
    stalemate = _board_from({"a8": "k", "b6": "Q", "c7": "K"}, white_to_move=False)
    assert engine.white_share(stalemate) == 50


def test_the_board_and_she_get_the_same_numbers():
    start("white")
    state = chess.board_state()
    assert state["bar"] is True and 40 <= state["white_share"] <= 60
    summary = chess._summary(chess._state["board"])
    assert "your chances" in summary["standing"]


def test_the_bar_can_be_turned_off(monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    start("white")
    asyncio_run(chess.app_call({"op": "settings", "bar": False}))
    try:
        assert chess.board_state()["white_share"] is None
    finally:
        asyncio_run(chess.app_call({"op": "settings", "bar": True}))


def test_a_big_swing_is_worth_a_word():
    moves = [{"san": "Nf3", "by": "you"}]
    text, speak = chess.board_news(moves, "", rng=random.Random(1), swing=(50, 85))
    assert "turned for you" in text and "50% to 85%" in text and speak
    text, _ = chess.board_news(moves, "", rng=random.Random(1), swing=(50, 60))
    assert "turned" not in text


def asyncio_run(coro):
    import asyncio

    return asyncio.run(coro)


# Roadmap 6.5.5 (owner, 2026-12-19): she plays herself; the engine is only the fallback (case D166).


class Brain:
    """A stand-in Core: `answers` are what her model says, in turn; None = her brain is out."""

    def __init__(self, tmp_path, answers):
        self.data_dir = tmp_path
        self.answers = list(answers)
        self.asked = []
        self.told = []

    async def choose_move(self, game, position, moves, *, plan="", difficulty=""):
        self.asked.append(
            {
                "game": game,
                "position": position,
                "moves": moves,
                "plan": plan,
                "level": difficulty,
            }
        )
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer

    async def publish(self, text, **kwargs):
        self.told.append(text)


def test_her_own_model_chooses_her_move_and_keeps_a_plan(tmp_path, monkeypatch):
    brain = Brain(
        tmp_path,
        [
            {"move": "Nc6", "plan": "Develop knights, then castle."},
            {"move": "d5", "plan": "Castle soon."},
        ],
    )
    monkeypatch.setattr(chess, "_ctx", brain)
    start("white", "hard")
    reply = play("e4")
    assert (
        reply["your_move"] == "Nc6"
        and reply["your_plan"] == "Develop knights, then castle."
    )
    assert "engine_moved" not in reply and "engine" not in chess._state["moves"][-1]
    asked = brain.asked[0]
    assert (
        asked["game"] == "chess" and "Nc6" in asked["moves"] and "e5" in asked["moves"]
    )
    assert (
        "You play black" in asked["position"]
        and "Moves so far: e4" in asked["position"]
    )
    assert asked["level"].startswith("hard") and asked["plan"] == ""
    play("d4")
    # Her plan comes back to her on the next move, so she leads a strategy.
    assert brain.asked[1]["plan"] == "Develop knights, then castle."
    assert chess._state["plan"] == "Castle soon."


def test_the_engine_moves_for_her_only_when_her_brain_is_out(tmp_path, monkeypatch):
    brain = Brain(
        tmp_path, [None, RuntimeError("limit"), {"move": "Kxe1", "plan": "x"}]
    )
    monkeypatch.setattr(chess, "_ctx", brain)
    start("white")
    for said in ("e4", "d4", "c4"):
        reply = play(said)
        assert reply["your_move"] and "your brain" in reply["engine_moved"]
        assert chess._state["moves"][-1]["engine"] is True
    assert len(brain.asked) == 3


def test_an_older_core_without_her_move_call_still_plays(tmp_path, monkeypatch):
    class Old:
        data_dir = tmp_path

    monkeypatch.setattr(chess, "_ctx", Old())
    start("white")
    assert play("e4")["your_move"] and chess._state["moves"][-1]["engine"] is True


def test_she_is_shown_checks_without_the_mark_and_her_answer_may_carry_it(
    tmp_path, monkeypatch
):
    brain = Brain(tmp_path, [{"move": "Qh4+", "plan": "Attack the king."}])
    monkeypatch.setattr(chess, "_ctx", brain)
    start("white")
    board = chess._state["board"]
    for san in OWNER_GAME[:11]:
        board.play(board.parse(san))
    # Black (her) to move: the queen's check on h4 is offered as "Qh4".
    asyncio.run(chess._her_turn(board))
    assert (
        "Qh4" in brain.asked[0]["moves"]
        and chess._state["moves"][-1]["san"] == "Qh4+"
    )


def test_on_the_board_she_hears_her_plan_with_the_moves(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "e5", "plan": "Fight for the centre."}, None])
    monkeypatch.setattr(chess, "_ctx", brain)
    monkeypatch.setattr(chess, "SHOW_S", {True: 0, False: 0})
    monkeypatch.setattr(chess, "CHAT_CHANCE", 1.0)
    asyncio.run(chess.app_call({"op": "new", "person_plays": "white"}))

    async def move(uci):
        await chess.app_call({"op": "move", "uci": uci})
        await chess.settled()

    asyncio.run(move("e2e4"))
    assert "Your plan, as you chose your move: Fight for the centre." in brain.told[-1]
    asyncio.run(move("g1f3"))
    # The engine's move is not hers: no plan of hers is claimed for it.
    assert "Your plan" not in brain.told[-1]
    state = asyncio.run(chess.app_call({"op": "state"}))
    assert state["moves"][-1]["engine"] is True


def test_a_move_she_chose_for_a_game_now_gone_is_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    start("white")
    old = chess._state["board"]
    old.play(old.parse("e4"))
    start("white")
    assert asyncio.run(chess._her_turn(old)) == "" and chess._state["moves"] == []


def test_the_plugin_asks_for_her_brain_to_play():
    toml = (ROOT.parent / "plugin.toml").read_text("utf-8")
    assert 'brain = ["play"]' in toml


def test_you_is_her_in_everything_she_reads():
    """aisuka D166 live check 2026-12-19: the tool result said "you_play" for
    the person and "your_plan" for her; she spoke of her own side as «Чёрные
    ответили конём»."""
    start("white")
    done = play("e4")
    assert done["you_play"] == "black" and done["the_person_plays"] == "white"
    assert done["your_move"] and done["person_move"] == "e4"
    assert done["your_move_words"].startswith("You ")
    assert not any(key.startswith(("her_", "she_")) for key in done)


def test_her_plan_reaches_her_reply_without_notation():
    """aisuka D177 (after #16 chess by voice): she played Nc6 and said «Мой ход:
    конь на f6», the next step of her plan."""
    assert (
        chess.plan_for_voice("Play Nc6 now, then Nf6 and O-O; e5 later.")
        == "Play the knight now, then the knight and castling; a pawn later."
    )
    assert chess.plan_for_voice("Hold the centre, castle soon.") == "Hold the centre, castle soon."


def test_every_move_she_is_told_about_asks_her_to_play_the_next_one_first():
    """aisuka D177: «слон на c4» was talked about and never played."""
    assert "every time the person names a move" in " ".join(chess.chess_move.__doc__.split())
    start("white")
    done = play("e4")
    assert "call chess_move with it at once" in done["note"]


def test_an_illegal_move_says_why_in_pieces():
    """aisuka D177 (after #17): «ферзь на f3» with his own knight there; she
    guessed «там моя пешка на e4 и слон»."""
    start("white")
    for said in ("e4", "Nf3"):
        play(said)
    wrong = play("Qf3")
    assert wrong["error"].startswith("not a legal move")
    assert wrong["why"] == "the person's own knight already stands there"
    assert chess.why_not(chess._state["board"], "Bb7") == "the person's bishop cannot go there now"


def test_a_first_move_said_with_the_request_is_played_at_once():
    """aisuka D177 (after #18): «…мой ход: пешка е два на е четыре» only
    started the game; e4 was never played."""
    import asyncio

    got = []

    class Params:
        async def result_callback(self, value):
            got.append(value)

    asyncio.run(chess.chess_new_game(Params(), person_plays="white", first_move="e4"))
    assert got[0]["person_move"] == "e4" and got[0]["your_move"]
    assert [m["san"] for m in chess._state["moves"]][:1] == ["e4"]


# Roadmap 6.5 item 6 "She sees the whole game" (owner bug 2026-12-20: in Battleship she
# named a wrong number of his ships): every line she hears carries the material, and a
# tool answers "how am I doing?" from the real board, never naming a square.


class _Params:
    async def result_callback(self, value):
        self.value = value


def test_the_situation_matches_the_board_after_a_few_moves(monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    start("white", "easy")
    play("e4")
    play("d4")
    reply = play("Nc3")
    board = chess._state["board"]
    text = reply["situation"]
    assert text == chess.situation()
    black = [p for p in board.squares if p and p.islower()]
    white = [p for p in board.squares if p and p.isupper()]
    worth = {"p": 1, "n": 3, "b": 3, "r": 5, "q": 9, "k": 0}
    mine = sum(worth[p] for p in black)
    theirs = sum(worth[p.lower()] for p in white)
    assert "You play black, the person plays white." in text
    assert "Your pieces: king, " in text and f"({mine} points of material)" in text
    assert f"({theirs} points)" in text
    if mine == theirs:
        assert "Material is even." in text
    assert "The bar: your chances " in text and text.endswith(("The person's move.", "The person is in check."))
    assert not SQUARE.findall(text), text


def test_the_situation_is_told_from_her_side_whichever_colour_she_plays(monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    start("black")  # she plays white
    chess._state["board"] = _board_from({"e1": "K", "e8": "k", "d1": "Q", "a2": "P", "h7": "p", "b8": "n"}, False)
    text = chess.situation()
    assert "You play white, the person plays black." in text
    assert "Your pieces: king, queen, pawn (10 points of material)." in text
    assert "The person's pieces: king, knight, pawn (4 points)." in text
    assert "You are ahead by 6 points of material." in text and text.endswith("The person's move.")
    start("white")  # she plays black
    chess._state["board"] = _board_from({"e1": "K", "e8": "k", "a1": "R", "h1": "R", "b7": "r"}, False)
    text = chess.situation()
    assert "Your pieces: king, rook (5 points of material)." in text
    assert "The person's pieces: king, 2 rooks (10 points)." in text
    assert "The person is ahead by 5 points of material." in text and text.endswith("Your move.")
    chess._state["board"] = _board_from({"e1": "K", "e8": "k", "e2": "Q"}, False)
    assert chess.situation().endswith("Your move. You are in check.")
    chess._state["result"] = "she won (the person resigned)"
    assert chess.situation().endswith("The game is over: you won, the person resigned.")


def test_every_board_line_she_hears_ends_with_the_material(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "e5", "plan": "Fight for the centre."}])
    monkeypatch.setattr(chess, "_ctx", brain)
    monkeypatch.setattr(chess, "SHOW_S", {True: 0, False: 0})
    asyncio_run(chess.app_call({"op": "new", "person_plays": "white"}))
    assert "Now: You play black, the person plays white. Your pieces: king, queen, 2 rooks" in brain.told[-1]

    async def move(uci):
        await chess.app_call({"op": "move", "uci": uci})
        await chess.settled()

    asyncio_run(move("e2e4"))
    told = brain.told[-1]
    assert "Now: You play black" in told and "Material is even." in told
    ask = next(told.find(w) for w in (" Say it now", " React", " Just keep it in mind") if w in told)
    assert 0 < told.index("Now:") < ask
    assert not SQUARE.findall(told.split("never name a square")[0]), told


def test_her_situation_tool_answers_from_the_board(monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    monkeypatch.setitem(chess._state, "board", None)
    params = _Params()
    asyncio_run(chess.chess_situation(params))
    assert params.value == {"situation": "No game of chess is going on."}
    start("white")
    asyncio_run(chess.chess_situation(params))
    assert "Your pieces: king, queen, 2 rooks, 2 bishops, 2 knights, 8 pawns (39 points of material)." in params.value["situation"]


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
    monkeypatch.setattr(chess, "_ctx", recorder)
    monkeypatch.setattr(chess, "_save_game", lambda: None, raising=False)

    async def run():
        # She plays black; white moved last and the side to move (black) is out.
        chess._state.update(her_white=False, result="")
        chess._finish(_Ended("checkmate", white_to_move=False))
        chess._state.update(result="")
        chess._finish(_Ended("draw", white_to_move=True))
        await chess.settled()

    asyncio.run(run())
    assert [game for game, _ in recorder.games] == ["Chess", "Chess"]
    assert _outcomes(recorder) == [{"owner": "win", "her": "loss"}, {"owner": "draw", "her": "draw"}]


def test_resigning_counts_as_her_win(monkeypatch, tmp_path):
    recorder = _Recorder(tmp_path)
    monkeypatch.setattr(chess, "_ctx", recorder)
    monkeypatch.setattr(chess, "_save_game", lambda: None, raising=False)
    got = []

    class Params:
        async def result_callback(self, value):
            got.append(value)

    async def run():
        await chess.new_game("white")
        await chess.chess_resign(Params())
        await chess.settled()

    asyncio.run(run())
    assert _outcomes(recorder) == [{"owner": "loss", "her": "win"}]


def test_an_older_core_without_ratings_keeps_the_game(monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    chess._state.update(result="she won")
    chess._record_result("Chess")  # nothing to call, nothing raised


def test_she_hears_the_score_against_the_owner_at_a_new_game(monkeypatch, tmp_path):
    class Scored(_Recorder):
        async def game_score(self, game):
            assert game == "Chess"
            return {"owner": 2, "her": 5, "draws": 1}

    monkeypatch.setattr(chess, "_ctx", Scored(tmp_path))
    monkeypatch.setattr(chess, "_save_game", lambda: None, raising=False)

    async def run():
        got = await chess.new_game("white")
        await chess.settled()
        return got

    got = asyncio.run(run())
    assert got["score"].endswith("you won 5, they won 2, draws: 1.")
    monkeypatch.setattr(chess, "_ctx", _Recorder(tmp_path))
    assert "score" not in asyncio.run(chess.new_game("white"))


def test_a_game_outlives_a_plugin_update(tmp_path, monkeypatch):
    """Case M329: after an update (the plugin loaded again) the unfinished game goes on."""

    class Ctx:
        data_dir = tmp_path

    monkeypatch.setattr(chess, "_ctx", Ctx())
    monkeypatch.setattr(chess, "_state", dict(chess._state))
    board = chess.Board.start()
    chess._start(board, "white", "hard")
    assert "error" not in chess.person_move("e2e4")
    before = (list(board.squares), board.white_to_move, board.castling, board.en_passant, list(board.history))
    moves = list(chess._state["moves"])
    chess._state.update(board=None, moves=[], level="normal")
    chess._load_game()
    again = chess._state["board"]
    assert again is not None
    assert (again.squares, again.white_to_move, again.castling, again.en_passant, again.history) == before
    assert chess._state["moves"] == moves and chess._state["level"] == "hard"


def test_a_stalemate_is_a_draw_that_says_why(monkeypatch):
    """Case CH11: the owner's own game, 2026-12-22, ended with a bare «Draw» that looked like a missed mate."""
    monkeypatch.setattr(chess, "_ctx", None)
    pieces = {"a8": "Q", "g8": "B", "h8": "k", "d7": "R", "f6": "N", "d5": "P", "f5": "P", "h5": "P", "c3": "K", "h2": "P"}
    board = _board_from(pieces, white_to_move=False)
    assert not board.in_check() and board.legal_moves() == []
    chess._state.update(board=board, her_white=False, result="", moves=[])
    chess._finish(board)
    state = chess.board_state()
    assert (state["result"], state["draw"]) == ("draw", "stalemate")
    assert "stalemate" in chess.situation() and "not checkmate" in chess.situation()
    assert "stalemate" in chess._summary(board)["result"]
    text, speak = chess.board_news([], "draw", why=chess.result_for_her())
    assert speak and "stalemate" in text
    # The same place with the king attacked is a mate, not a draw.
    mated = _board_from({**pieces, "g8": "R"}, white_to_move=False)
    chess._state.update(board=mated, result="")
    chess._finish(mated)
    state = chess.board_state()
    assert (state["result"], state["draw"]) == ("the person won", "")


def test_too_few_pieces_is_a_draw_that_says_why(monkeypatch):
    monkeypatch.setattr(chess, "_ctx", None)
    board = _board_from({"a1": "K", "h8": "k", "d1": "B"})
    chess._state.update(board=board, her_white=False, result="", moves=[])
    chess._finish(board)
    assert chess.board_state()["draw"] == "material"
    assert "enough pieces" in chess.situation()


def test_the_board_names_the_active_character():
    """Chess 2.0: the row beside the board says who plays; an older Core sends no name."""
    sender = {"companion": {"name": "Jarvis", "gender": "male", "body": False}}
    state = asyncio.run(chess.app_call({"op": "state", "from": sender}))
    assert state["her_name"] == "Jarvis"
    assert asyncio.run(chess.app_call({"op": "state"}))["her_name"] == ""
    bad = asyncio.run(chess.app_call({"op": "move", "uci": "a1a9", "from": sender}))
    assert bad["her_name"] == "Jarvis" and bad["error"]


# The owner's game with her, 2026-12-23, level normal, every move her model's own:
# in 13 moves she gave a queen, two bishops and two knights for four pawns.
OWNER_GAME = (
    "c4 e5 f4 Nf6 fxe5 Ne4 d3 d5 dxe4 dxe4 e3 Qd6 exd6 Be6 b3 Bxd6 Nc3 Bxc4 "
    "bxc4 Bxh2 Rxh2 Nc6 Nxe4 Nd4 Qxd4 Rd8"
).split()


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
def test_the_blunders_of_the_owners_game_are_not_offered_again(level):
    board = engine.Board.start()
    lost = {11: "Qd6", 17: "Bxc4", 19: "Bxh2", 23: "Nd4"}
    for i, san in enumerate(OWNER_GAME):
        if i in lost:
            assert san == lost[i]
            offered = [board.san(m) for m, _ in engine.sound_moves(board, level)]
            assert offered and san not in offered
        board.play(board.parse(san))


# -- she gives nothing away (owner, 2026-12-23: "she just gives her pieces away") --


@pytest.mark.parametrize("level", ["easy", "normal", "hard"])
@pytest.mark.parametrize(
    ("line", "bad"),
    [
        # Her queen for a guarded pawn.
        ("e4 e5 Bc4 Qh4 Nc3", "Qxf2+ Qxe4+"),
        # Her knight for a guarded pawn.
        ("e4 Nf6 e5 Nd5 d4 d6 Nf3", "Nb4 Nf4 Ne3 Nc3"),
        # A knight attacked by a pawn has to leave.
        ("e4 Nf6 e5", "a6 h6 Nc6 d6 e6 Rg8"),
        # Mate in one is threatened on f7.
        ("e4 e5 Bc4 Nc6 Qh5", "Nf6 a6 h6 d6 b6"),
    ],
)
def test_moves_that_lose_a_piece_are_never_offered(level, line, bad):
    board = engine.Board.start()
    for san in line.split():
        board.play(board.parse(san))
    offered = {board.san(m) for m, _ in engine.sound_moves(board, level)}
    legal = {board.san(m) for m in board.legal_moves()}
    assert offered and offered <= legal
    if line.endswith("Nf3"):  # c3 is guarded; b4, f4 and e3 lose the knight, b6 does not
        assert "Ne3" not in offered and "Nc3" not in offered and "Nf4" not in offered
    else:
        assert not offered & set(bad.split())


def test_she_chooses_among_several_sound_moves_not_one():
    """Owner, 2026-12-19: she plays herself. The engine only drops the blunders."""
    board = engine.Board.start()
    board.play(board.parse("e4"))
    for level, least in (("easy", 6), ("normal", 5), ("hard", 3)):
        assert len(engine.sound_moves(board, level)) >= least


def test_a_mate_in_one_is_played_and_a_lost_side_still_moves():
    board = engine.Board.start()
    for san in ("f3", "e5", "g4"):
        board.play(board.parse(san))
    assert [board.san(m) for m, _ in engine.sound_moves(board, "easy")] == ["Qh4#"]
    lost = _board_from({"h8": "k", "a1": "K", "b7": "R", "c1": "Q"}, False)
    assert engine.sound_moves(lost)


def test_she_is_told_what_each_offered_move_does(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "Bxg4", "plan": "Keep the queen."}])
    monkeypatch.setattr(chess, "_ctx", brain)
    start("white")
    play("e4")  # the engine is not asked here: the answer names no legal move
    board = chess._state["board"] = engine.Board.start()
    for san in ("e4", "d5", "Qg4"):
        board.play(board.parse(san))
    brain.answers = [{"move": "Bxg4", "plan": "Keep the queen."}]
    asyncio.run(chess._her_turn(board))
    asked = brain.asked[-1]
    assert asked["moves"] == ["Bxg4"] and "Bxg4 (takes a queen)" in asked["position"]
    assert "engine" not in chess._state["moves"][-1]


def test_a_move_the_engine_left_out_is_not_played(tmp_path, monkeypatch):
    brain = Brain(tmp_path, [{"move": "Qxf2", "plan": "Attack."}])
    monkeypatch.setattr(chess, "_ctx", brain)
    start("white")
    board = chess._state["board"]
    for san in ("e4", "e5", "Bc4", "Qh4", "Nc3"):
        board.play(board.parse(san))
    asyncio.run(chess._her_turn(board))
    assert not chess._state["moves"][-1]["san"].startswith("Qxf2")


def test_she_does_not_move_a_piece_there_and_straight_back(tmp_path, monkeypatch):
    """Case CH19, live game 2026-12-23: her knight went there and back eight times."""
    board = engine.Board.start()
    for san in ("e4", "e5", "Nf3", "Nc6", "a3", "Nf6"):
        board.play(board.parse(san))
    # White moves next; her last knight move was to f3.
    for level in engine.LEVELS:
        offered = {m.uci for m, _ in engine.sound_moves(board, level, "g1f3")}
        assert offered and "f3g1" not in offered
    brain = Brain(tmp_path, [{"move": "Nf6", "plan": ""}, {"move": "Ng8", "plan": ""}])
    monkeypatch.setattr(chess, "_ctx", brain)
    start("white")
    play("e3")
    play("h3")
    assert "Ng8" not in brain.asked[1]["moves"] and len(brain.asked[1]["moves"]) >= 4


def test_going_back_is_still_offered_when_it_is_needed_or_takes():
    back, other = engine.Move(21, 6), engine.Move(8, 16)  # f3g1, a2a3
    board = engine.Board.start()
    lead = engine.BACK_WORTH + 1
    assert engine._without_going_back(board, [(back, 0)], "g1f3") == [(back, 0)]
    needed = [(back, 0), (other, -lead)]
    assert engine._without_going_back(board, needed, "g1f3") == needed
    board.squares[back.end] = "q"  # something to take there
    takes = [(back, 0), (other, 0)]
    assert engine._without_going_back(board, takes, "g1f3") == takes


def test_she_is_told_not_to_guess_the_persons_gender():
    """Case CH20."""
    text, _ = chess.board_news([{"san": "Rd1", "by": "you"}], "", _quiet())
    assert "man or a woman" in text and "«сдаёшься»" in text
    # Said with every move by voice too.
    assert "man or a woman" in chess._words([{"san": "Rd1", "by": "you"}])["note"]


def test_a_remark_is_told_early_enough_to_land_with_the_move():
    """D166/D167 live 2026-12-24: her line came 6-8 s after the move."""
    assert chess.news_delay(walk=True, speak=True) <= chess.SHOW_S[True] - chess.LEAD_S
    assert chess.news_delay(walk=True, speak=False) == chess.SHOW_S[True]
    assert chess.news_delay(walk=False, speak=True) == 0.0


def test_in_a_whole_game_on_the_board_she_speaks_a_few_times(tmp_path, monkeypatch):
    """Case CH24: the moves of a real game on the board, her model always with a plan to tell."""
    spoken = []

    class Chatty:
        data_dir = tmp_path

        async def choose_move(self, game, position, moves, **kwargs):
            return {"move": moves[0], "plan": "Hold the centre."}

        async def publish(self, text, *, requires_reply, **kwargs):
            spoken.append(requires_reply)

    monkeypatch.setattr(chess, "_ctx", Chatty())
    monkeypatch.setattr(chess, "SHOW_S", {True: 0, False: 0})
    monkeypatch.setattr(chess, "_rng", random.Random(5))

    async def run():
        await chess.app_call({"op": "new", "person_plays": "white"})
        await chess.settled()
        spoken.clear()
        for _ in range(14):
            if chess._state["result"]:
                break
            best = engine.sound_moves(chess._state["board"], "easy")[0][0]
            await chess.app_call({"op": "move", "uci": best.uci})
            await chess.settled()

    asyncio.run(run())
    assert len(spoken) >= 12
    assert sum(spoken) <= len(spoken) / 3


def test_the_tile_speaks_the_apps_languages():
    """aisuka D311: the tile said «her move» in every language."""
    start("white")
    tile = asyncio.run(chess.chess_tile())
    assert tile["value"] in ("your move", "opponent's move")
    assert tile["words"]["uk"]["value"] in ("ваш хід", "хід суперника")
    for result, key in (("she won (the person resigned)", "lost"), ("the person won", "won"), ("draw", "draw")):
        chess._state["result"] = result
        tile = asyncio.run(chess.chess_tile())
        assert tile["words"]["ru"]["value"] == chess._TILE_WORDS["ru"][key]
    chess._state["result"] = None


def test_the_person_can_resign_on_the_board(tmp_path, monkeypatch):
    """Owner, 2026-12-28: only her voice tool could end a game; the board had no such button."""
    told, games = [], []

    class Core:
        data_dir = tmp_path

        async def publish(self, text, **kwargs):
            told.append(text)

        async def choose_move(self, game, position, moves, **kwargs):
            # The person gives up while she is still thinking.
            state = await chess.app_call({"op": "resign"})
            assert state["result"] == chess.RESIGNED and state["legal"] == []
            return {"move": moves[0], "plan": "Win."}

        async def record_game(self, game, players):
            games.append({p["role"]: p["outcome"] for p in players})

    monkeypatch.setattr(chess, "_ctx", Core())
    monkeypatch.setattr(chess, "SHOW_S", {True: 0, False: 0})

    async def run():
        await chess.app_call({"op": "new", "person_plays": "white"})
        await chess.settled()
        told.clear()
        await chess.app_call({"op": "move", "uci": "e2e4"})
        await chess.settled()
        return await chess.app_call({"op": "resign"})  # a second tap changes nothing

    state = asyncio.run(run())
    assert state["result"] == chess.RESIGNED and len(state["moves"]) == 1
    assert len(told) == 1 and "gives up the game now. You play black and win." in told[0]
    # Live check 2026-12-29: she thanked for the game and never said who won.
    assert "that they give up and the game is yours" in told[0] and "«сдаёшься»" in told[0] and "nothing about pieces" in told[0]
    assert games == [{"owner": "loss", "her": "win"}]


def test_no_ready_line_is_put_into_her_mouth():
    """Owner's games, 2026-12-28: «интересно, что у тебя на уме», an example in the ask, was said again and again."""
    assert "на уме" not in chess.NO_GENDER
    # An example of what not to say was said back too (live check 2026-12-29).
    assert "задумала" not in chess.NO_GENDER and "present or the future tense" in chess.NO_GENDER


def test_she_knows_who_resigned(monkeypatch):
    """Owner's game, 2026-12-28: she played white, won, and said «белые сдались»."""
    monkeypatch.setattr(chess, "_ctx", None)
    got = []

    class Params:
        async def result_callback(self, value):
            got.append(value)

    async def run():
        await chess.new_game("black")
        await chess.chess_resign(Params())

    asyncio.run(run())
    assert "The person, who plays black, gives up the game now. You play white and win." in got[0]["note"]
    assert got[0]["result"] == "you won, the person resigned"
