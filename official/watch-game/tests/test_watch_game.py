"""«Watches you play», its part in Core: the voice, the page, the moments (cases WG*).

The PC with the game and Core's eyes are made up here. Run with::

    cd <aiko>/server && PYTHONPATH=. uv run pytest <aiko-plugins>/official/watch-game
"""

from __future__ import annotations

import asyncio
import base64
import importlib
import json
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiko.sdk import DeviceUnavailable, Match, PluginConfig, PluginContext
from aiko.sdk.watching import GameWatch

PLUGIN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PLUGIN / "server"))
plugin = importlib.import_module("watch_game")

GAMES = [{"name": "Made-up Quest", "folder": "D:\\Games\\Quest"}]


class Pc:
    """The part on the gaming PC: answers `watch` with the steps it is given."""

    def __init__(self, *steps):
        self.connected, self.pc_name, self.got = True, "GAMING-PC", []
        self.steps = list(steps)
        self.listener = self.connection = None

    def on_message(self, listener):
        self.listener = listener

    def on_connection(self, listener):
        self.connection = listener

    async def send(self, message):
        if not self.connected:
            raise DeviceUnavailable("not there")
        self.got.append(message)
        if message["do"] == "watch":
            for step in self.steps:
                await self.says(**step)
        elif message["do"] == "stop":
            await self.says(step="off")
        elif message["do"] == "peek":
            await self.listener({"event": "peek", "picture": "cGlj"})

    async def says(self, step, **more):
        await self.listener({"event": "state", "step": step, **more})


class Eyes:
    """Core's side of `ctx.watch`."""

    def __init__(self):
        self.ready, self.game, self.talk = True, "", "normal"
        self.moments, self.params = [], []

    async def set_talk(self, talk):
        self.talk = talk
        return talk

    async def start(self, game, params):
        self.game = game
        self.params.append(params)
        return "" if self.ready else "her eyes are off"

    async def stop(self):
        self.game = ""

    async def moment(self, pictures):
        self.moments.append(pictures)
        return True


@pytest.fixture
def made(monkeypatch):
    def make(*steps, owner=True):
        pc, eyes = Pc(*steps), Eyes()
        screen = SimpleNamespace(games=GAMES, playing=None)
        opened = []

        async def open_app(_plugin, _params, app, place, _words):
            opened.append((app, place))
            return {"opened": True}

        services = SimpleNamespace(
            device=lambda _id: pc,
            screen=lambda _id: screen,
            watch=lambda _id: GameWatch(eyes),
            open_app=open_app,
        )
        ctx = PluginContext(
            plugin_id="watch-game",
            config=PluginConfig(),
            permissions={"screen": ["look", "source", "watch"], "device": ["programs"]},
            _services=services,
        )
        monkeypatch.setattr(plugin, "is_owner", lambda _params: owner)
        plugin.register(ctx)
        watching = ctx.sensors[0]._watching
        return SimpleNamespace(
            ctx=ctx, pc=pc, eyes=eyes, screen=screen, opened=opened, watching=watching
        )

    return make


async def use(made_one, name, **arguments):
    tool = next(t for t in made_one.ctx.tools if t.__name__ == name)
    answers = []

    async def result(answer):
        answers.append(answer)

    params = SimpleNamespace(result_callback=result)
    await tool(params, **arguments)
    return answers[0]


# ---- «let's play» ---------------------------------------------------------------------


async def test_lets_play_starts_obs_and_then_the_game_named(made):
    it = made({"step": "starting"}, {"step": "waiting"})
    answer = await use(it, "get_ready_to_play", game="made-up quest")
    assert answer["ready"] and 'open_on_pc("made-up quest")' in answer["note"]
    assert it.pc.got == [{"do": "watch", "games": GAMES, "game": "Made-up Quest"}]
    await it.pc.says(step="watching", game="Made-up Quest")
    assert it.eyes.game == "Made-up Quest" and it.eyes.params[0] is not None


async def test_any_game_will_do(made):
    """A name that is not on the list must not keep her from watching what is opened."""
    it = made({"step": "waiting"})
    assert (await use(it, "get_ready_to_play", game="Some Unknown Game"))["ready"]
    assert it.pc.got[-1]["game"] == ""
    assert (await use(it, "get_ready_to_play"))["ready"]


async def test_the_first_time_waits_for_the_persons_press(made):
    it = made({"step": "missing"})
    answer = await use(it, "get_ready_to_play")
    assert answer["ready"] is False and "press" in answer["why"]
    assert it.opened == [("game", "setup")] and it.ctx.next_step == "game"
    assert {"do": "install"} not in it.pc.got
    await it.watching.call({"op": "install"})
    assert it.pc.got[-2:] == [{"do": "install"}, {"do": "watch", "games": GAMES, "game": ""}]
    await it.pc.says(step="off")
    assert it.ctx.next_step == ""


async def test_she_says_why_it_did_not_work(made, monkeypatch):
    it = made({"step": "problem", "problem": "start"})
    assert (await use(it, "get_ready_to_play"))["why"] == "OBS did not start"
    assert it.ctx.status.error is True
    it.pc.connected = False
    assert "app is not open" in (await use(it, "get_ready_to_play"))["why"]
    monkeypatch.setattr(plugin, "READY_S", 0.02)
    slow = made()
    answer = await use(slow, "get_ready_to_play")
    assert answer["ready"] and "is starting" in answer["note"]
    slow.eyes.ready = False
    assert "turned off" in (await use(slow, "get_ready_to_play"))["why"]


async def test_asked_again_while_she_already_sees_the_game(made, monkeypatch):
    """WG29: «watching» was put back to «starting», and she said that OBS did not start."""
    monkeypatch.setattr(plugin, "READY_S", 0.02)
    it = made({"step": "watching", "game": "Made-up Quest"})
    await use(it, "get_ready_to_play")
    it.pc.steps.clear()  # its answer waits behind her first look
    assert await use(it, "get_ready_to_play") == {"ready": True, "watching": "Made-up Quest"}


async def test_nobody_but_the_owner(made):
    it = made({"step": "waiting"}, owner=False)
    for name, arguments in (
        ("get_ready_to_play", {}),
        ("stop_watching_play", {}),
        ("change_game_watching", {"setting": "auto", "value": "on"}),
    ):
        assert "owner" in (await use(it, name, **arguments))["error"]
    assert it.pc.got == [] and it.watching.auto is False


# ---- moments ----------------------------------------------------------------------------


def moment():
    jpeg = base64.b64encode(b"picture").decode()
    return {"event": "moment", "kind": "calm", "pictures": [{"age": 1.0, "jpeg": jpeg}]}


async def test_a_moment_goes_to_her_eyes_only_while_she_watches(made):
    it = made({"step": "waiting"})
    await it.pc.listener(moment())
    await it.pc.says(step="watching", game="Hades")
    await it.pc.listener(moment())
    await it.pc.listener(moment())  # she still looks at the one before
    await asyncio.sleep(0.01)
    assert it.eyes.moments == [[(b"picture", 1.0)]]
    await it.pc.listener({"event": "moment", "pictures": [{"age": 0}]})  # broken: logged
    await asyncio.sleep(0.01)
    assert len(it.eyes.moments) == 1


async def test_the_pc_gone_and_back(made):
    it = made({"step": "watching", "game": "Hades"})
    await use(it, "get_ready_to_play")
    it.pc.connected = False
    await it.pc.connection(False)
    assert it.eyes.game == "" and it.watching.step == "no_pc"
    it.pc.connected = True
    await it.pc.connection(True)
    assert it.eyes.game == "Hades"
    assert (await use(it, "stop_watching_play"))["watching"] is False
    await it.pc.connection(True)  # nobody wants it now: it only asks how things are
    assert it.pc.got[-1] == {"do": "state"}


async def test_what_core_watches_by_itself_is_left_alone(made):
    it = made()
    it.eyes.game = "WARNO"
    await it.pc.says(step="off")
    assert it.eyes.game == "WARNO"


# ---- by itself --------------------------------------------------------------------------


async def test_it_starts_with_a_game_only_when_chosen_and_not_after_enough(made):
    it = made({"step": "watching", "game": "Made-up Quest"})
    await it.pc.says(step="off")
    it.screen.playing = GAMES[0]
    await it.watching.tick()
    assert it.pc.got == []
    await it.watching.call({"op": "set", "setting": "auto", "value": True})
    await it.watching.tick()
    assert it.watching.step == "watching"
    await it.watching.call({"op": "stop"})
    before = len(it.pc.got)
    await it.watching.tick()
    assert len(it.pc.got) == before  # «enough» holds for this game
    # Another window for a moment, or no game told of while the picture changes, is not
    # leaving it: on 2026-12-29 OBS was back 3 s after «stop watching» (WG22).
    now = [0.0]
    began = time.time()
    it.watching._clock, it.watching._wall = lambda: now[0], lambda: began + now[0]
    for now[0], playing in ((1, None), (4, GAMES[0]), (7, None), (300, None), (303, GAMES[0])):
        it.screen.playing = playing
        await it.watching.tick()
    assert len(it.pc.got) == before and it.watching.step == "off"
    for now[0], playing in ((400, None), (401 + plugin.LEFT_S, None), (402 + plugin.LEFT_S, GAMES[0])):
        it.screen.playing = playing
        await it.watching.tick()
    assert it.watching.step == "watching"


async def test_obs_does_not_come_back_by_itself_in_the_same_minutes(made):
    """WG30: closed by an update, it was back 14 s later, and the game fell to 30 frames."""
    it = made({"step": "watching", "game": "Made-up Quest"})
    await it.pc.says(step="off")
    await it.watching.call({"op": "set", "setting": "auto", "value": True})
    it.screen.playing = GAMES[0]
    await it.watching.tick()
    assert it.watching.step == "watching"
    # The plugin again, after its update: another object, the same folder.
    began = time.time()
    now = [14.0]
    again = plugin.GameWatching(it.ctx, wall=lambda: began + now[0])
    again.step = "off"
    before = len(it.pc.got)
    await again.tick()
    assert len(it.pc.got) == before
    now[0] = plugin.REST_S + 5
    await again.tick()
    assert it.pc.got[-1]["do"] == "watch"
    # Asked for, it comes at once.
    now[0] = 14.0
    before = len(it.pc.got)
    await again.start()
    assert len(it.pc.got) == before + 1


async def test_a_game_that_has_only_just_started_is_not_started_again(made):
    it = made({"step": "waiting", "game": "Made-up Quest"})
    answer = await use(it, "get_ready_to_play", game="Made-up Quest")
    assert answer["ready"] and "open_on_pc" not in answer["note"]
    assert "Do not start it again" in answer["note"]


async def test_what_was_known_before_is_not_taken_for_an_answer(made):
    """2026-12-29: «watching» came 4 ms after the question, seconds before there was a picture."""
    it = made({"step": "starting"}, {"step": "watching", "game": "Hades"})
    it.watching.step = "problem"
    assert (await use(it, "get_ready_to_play"))["watching"] == "Hades"


async def test_obs_with_no_game_for_long_is_closed(made):
    it = made({"step": "waiting"})
    now = [0.0]
    it.watching._clock = lambda: now[0]
    await it.watching.start()
    now[0] = plugin.IDLE_S - 1
    await it.watching.tick()
    assert it.watching.step == "waiting"
    now[0] = plugin.IDLE_S + 1
    await it.watching.tick()
    assert it.pc.got[-1] == {"do": "stop"} and it.watching.step == "off"


# ---- settings, by voice and on the page -----------------------------------------------------


async def test_a_change_by_voice_lights_up_and_can_be_taken_back(made):
    it = made()
    answer = await use(it, "change_game_watching", setting="talk", value="rare")
    assert answer["changed"] == "talk" and it.opened == [("game", "talk")]
    assert it.eyes.talk == "rare"
    assert (await it.watching.call({"op": "state"}))["changed"] == {
        "setting": "talk",
        "from": "normal",
        "to": "rare",
    }
    view = await it.watching.call({"op": "undo"})
    assert view["talk"] == "normal" and view["changed"] is None
    await use(it, "change_game_watching", setting="auto", value="on")
    assert json.loads((it.ctx.data_dir / "settings.json").read_text()) == {
        "auto": True,
        "journal": True,
    }
    assert made().watching.auto is True  # after a restart too


@pytest.mark.parametrize("setting, value", [("auto", "maybe"), ("talk", "never"), ("x", "on")])
async def test_a_setting_that_does_not_exist_changes_nothing(made, setting, value):
    it = made()
    answer = await use(it, "change_game_watching", setting=setting, value=value)
    assert "error" in answer and it.opened == []


async def test_the_page_shows_what_she_sees(made):
    it = made({"step": "watching", "game": "Hades"})
    assert "picture" not in await it.watching.call({"op": "state"})
    assert (await it.watching.call({"op": "peek"}))["picture"] is None
    await it.watching.call({"op": "start"})
    view = await it.watching.call({"op": "peek"})
    assert (view["picture"], view["game"], view["pc"]) == ("cGlj", "Hades", "GAMING-PC")


def test_the_page_has_every_word_in_five_languages_and_every_place():
    blocks = re.findall(r"\n    (en|uk|ru|es|ja): \{(.*?)\n    \},", plugin.PAGE, re.DOTALL)
    keys = {lang: set(re.findall(r"(\w+): '", body)) for lang, body in blocks}
    assert set(keys) == {"en", "uk", "ru", "es", "ja"}
    assert all(k == keys["en"] for k in keys.values())
    problems = {"start_" if p == "start" else p for p in plugin.PROBLEMS}
    assert problems <= keys["en"]
    for place in plugin.PLACES:
        assert f'data-aiko="{place}"' in plugin.PAGE
    for words in (*plugin.STATUS.values(), *plugin.PLACES.values(), plugin.TITLE):
        assert set(words) == {"en", "uk", "ru", "es", "ja"}


FIFTH = Match("Made-up Quest", "fifth place", 1000.0, 12, {"map": "Lake", "place": "5"})


async def test_a_match_is_written_down_by_itself(made):
    """WG17: by game, the newest first, and there again after a restart."""
    it = made()
    (listener,) = it.ctx.match_listeners
    listener(FIFTH)
    listener(Match("Another Game"))
    view = await it.watching.call({"op": "matches"})
    assert view["games"] == [
        {"name": "Another Game", "matches": 1},
        {"name": "Made-up Quest", "matches": 1},
    ]
    view = await plugin.GameWatching(it.ctx).call({"op": "matches", "game": "Made-up Quest"})
    (match,) = view["matches"]
    assert (match["result"], match["minutes"], match["fields"]["map"]) == ("fifth place", 12, "Lake")


async def test_a_match_is_put_right_by_voice(made):
    """WG18: that match and that thing only."""
    it = made()
    for _ in range(2):
        it.watching.on_match(FIFTH)
    before = it.watching.view()["journal_version"]
    answer = await use(it, "correct_match_journal", field="Place", value="2")
    assert answer["now"]["fields"] == {"map": "Lake", "place": "2"}
    assert it.watching.view()["journal_version"] > before
    await use(it, "correct_match_journal", field="map", match_id=1)
    told = await use(it, "look_in_match_journal", game="made-up quest")
    assert [m["fields"] for m in told["matches"]] == [{"map": "Lake", "place": "2"}, {"place": "5"}]
    assert "error" in await use(it, "correct_match_journal", field="map", value="x", match_id=9)
    await use(it, "correct_match_journal", field="", forget=True)
    assert [m["id"] for m in it.watching.journal.last()] == [1]


async def test_the_journal_is_the_persons(made):
    """WG19: off means nothing new; one match or all of a game can go."""
    it = made()
    for _ in range(3):
        it.watching.on_match(FIFTH)
    await use(it, "change_game_watching", setting="journal", value="off")
    it.watching.on_match(FIFTH)
    assert it.opened[-1] == ("game", "journal") and it.watching.changed["to"] is False
    view = await it.watching.call({"op": "forget_match", "id": 2, "game": "Made-up Quest"})
    assert [m["id"] for m in view["matches"]] == [3, 1]
    again = plugin.GameWatching(it.ctx)
    assert not again.keeps and not again.auto and len(again.journal.last()) == 2
    view = await it.watching.call({"op": "forget_game", "game": "Made-up Quest"})
    assert view == {"games": [], "game": "", "matches": []}
    await use(it, "change_game_watching", setting="journal")
    assert not it.watching.keeps  # only shown


@pytest.mark.parametrize(
    ("steps", "answer"),
    [
        ([{"step": "watching", "game": "Made-up Quest"}], {"watching": True, "game": "Made-up Quest"}),
        ([{"step": "waiting"}], {"watching": True}),
        ([{"step": "missing"}], None),
        ([{"step": "problem", "problem": "start"}], None),
    ],
)
async def test_follow_my_game_starts_obs_too(made, steps, answer):
    """WG28: Core's own tool was called, and a match was watched by screenshots."""
    it = made(*steps)
    (starter,) = it.ctx.watch_starters
    said = await starter(SimpleNamespace(), "Made-up Quest")
    assert (said is None) if answer is None else (answer.items() <= said.items())
    assert it.watching.wanted is (answer is not None)
    assert await made(*steps, owner=False).ctx.watch_starters[0](SimpleNamespace(), "x") is None


def _match(place, landing="", squad="", *, ended=1000.0, where="Isle", **fields):
    fields = {"map": where, "place": str(place), "landing": landing, "squad": squad, **fields}
    return Match("Made-up Quest", "over", ended, 10, {k: v for k, v in fields.items() if v})


@pytest.mark.parametrize(
    ("matches", "known", "said"),
    [
        # Better at the mill, worse at the lake: both, with how many matches.
        (
            [_match(p, "Mill") for p in (2, 3, 4)]
            + [_match(p, "Lake") for p in (15, 14, 18)]
            + [_match(p, "Fort") for p in (8, 9, 7, 8)],
            {"map": "isle"},
            ["«Mill» on isle it goes better, usual place 3 in 3 matches, 9 elsewhere",
             "«Lake» on isle it goes worse, usual place 15 in 3 matches, 7 elsewhere"],
        ),
        # Too few matches, another map, or places next to each other: nothing.
        ([_match(p, "Mill") for p in (1, 1, 1)] + [_match(20, "Lake")] * 6, {"map": "Isle"}, []),
        ([_match(1, "Mill")] * 5 + [_match(20, "Lake")] * 5, {"map": "Coast"}, []),
        ([_match(5, "Mill")] * 5 + [_match(7, "Lake")] * 5, {"map": "Isle"}, []),
        # A character: only the better one is named.
        (
            [_match(3, squad="Cook, Digger")] * 5 + [_match(12, squad="Digger, Fisher")] * 5,
            {"squad": "Cook, Fisher, Singer"},
            ["With «Cook» in the squad it goes better: usual place 3 in 5 matches, 12 without"],
        ),
    ],
)
async def test_what_earlier_matches_show(made, matches, known, said):
    """WG26: counted, with how many matches, and silent when they prove nothing."""
    it = made()
    for match in matches:
        it.watching.on_match(match)
    (past,) = it.ctx.match_pasts
    lines = past("Made-up Quest", known).splitlines()
    assert len(lines) == len(said) and all(s in line for s, line in zip(said, lines, strict=True))
    assert past("Another Game", known) == ""
    assert "land" not in past("Made-up Quest", {**known, "landing": "Fort"})
    it.watching.keeps = False
    assert past("Made-up Quest", known) == ""


async def test_a_word_about_the_evening(made, monkeypatch):
    """WG27: once, after the game is closed, from what is written down of this evening."""
    it = made()
    asked, told, clock = [], [], SimpleNamespace(t=0.0)

    async def think(request, *, as_her=False):
        asked.append((request, as_her))
        return " Good evening's work. "

    async def tell(text):
        told.append(text)
        return True

    monkeypatch.setattr(it.ctx, "think", think)
    monkeypatch.setattr(it.ctx, "tell_owner", tell)
    it.watching._clock = it.watching._evening._clock = lambda: clock.t

    async def wait(seconds):
        for _ in range(2):
            await it.watching.tick()
            clock.t += seconds
        await it.watching.tick()
        if it.watching._word:
            await it.watching._word

    it.watching.on_match(_match(19, ended=1000.0))
    it.watching.on_match(_match(4, ended=90_000.0, own_damage="800", habit="late to the ring"))
    await wait(0)
    it.screen.playing = {"name": "Made-up Quest"}
    await wait(plugin.EVENING_S)
    it.screen.playing = None
    await wait(plugin.EVENING_S / 4)
    assert not asked
    it.watching.on_match(_match(2, ended=91_000.0, own_damage="1200"))
    await wait(plugin.EVENING_S)
    await wait(plugin.EVENING_S)
    ((request, as_her),) = asked
    assert as_her and told == ["Good evening's work."]
    assert "2 matches" in request and "place 4, place 2." in request and "19" not in request
    assert "own damage: about 1000 a match" in request and "late to the ring" in request
    it.watching.on_match(_match(3, ended=92_000.0))
    await wait(plugin.EVENING_S)
    assert len(told) == 1  # one more match is no new evening


@pytest.mark.parametrize(
    ("before", "tonight", "said", "unsaid"),
    [
        ([9] * 6, [6, 1], ["WON 1", "better than their usual", "no advice"], ["poor"]),
        ([], [18, 15, 20], ["poor evening"], ["WON", "usual"]),
        ([5] * 6, [5, 6], ["like their usual"], ["poor", "WON"]),
    ],
)
async def test_an_evening_is_judged_by_code(made, before, tonight, said, unsaid):
    """WG27: the model called three places near the last «not bad»."""
    it = made()
    for ended, places in ((1000.0, before), (90_000.0, tonight)):
        for place in places:
            it.watching.on_match(_match(place, ended=ended))
    facts = plugin.of_evening(it.watching._of("Made-up Quest"))
    assert all(text in facts.lower() or text in facts for text in said), facts
    assert not any(text in facts for text in unsaid), facts


async def test_her_answer_goes_by_what_was_counted(made):
    it = made()
    for place in (2, 4, 6):
        it.watching.on_match(_match(place))
    told = await use(it, "look_in_match_journal")
    assert "- Isle: usual place 4 in 3 matches." in told["counted"]["Made-up Quest"]


async def test_the_journal_is_read_page_by_page(made):
    """WG36: a wide window asks for as many matches as it holds."""
    it = made()
    for place in range(1, 6):
        it.watching.on_match(_match(str(place)))
    pages = [
        [m["id"] for m in (await it.watching.call({"op": "matches", "most": 2, "skip": skip}))["matches"]]
        for skip in (0, 2, 4, 6)
    ]
    assert pages == [[5, 4], [3, 2], [1], []]


async def test_a_broken_journal_is_set_aside(made):
    it = made()
    it.watching.on_match(FIFTH)
    file = Path(it.ctx.data_dir) / "matches" / "journal.json"
    file.write_text("{half", encoding="utf-8")
    again = plugin.GameWatching(it.ctx)
    again.on_match(FIFTH)
    assert len(again.journal.last()) == 1
    assert [f.read_text() for f in file.parent.glob("journal-broken-*")] == ["{half"]


async def test_the_journal_is_for_the_owner_only(made):
    """WG20."""
    it = made(owner=False)
    it.watching.on_match(FIFTH)
    assert "error" in await use(it, "look_in_match_journal")
    assert "error" in await use(it, "correct_match_journal", field="", forget=True)
    assert len(it.watching.journal.last()) == 1


async def test_stop_watching_over_her_orb_closes_obs_too(made):
    """Core's own switch ends her looks only; on 2026-12-29 OBS went on (WG23)."""
    it = made({"step": "watching", "game": "Made-up Quest"})
    await it.pc.says(step="off")
    await it.watching.call({"op": "set", "setting": "auto", "value": True})
    it.screen.playing = {"name": "Made-up Quest"}
    await it.watching.tick()
    assert it.watching.step == "watching"
    await it.eyes.stop()
    await it.watching.tick()
    assert it.pc.got[-1]["do"] == "watch"  # it may be a blink of her eyes
    await it.watching.tick()
    assert it.pc.got[-1] == {"do": "stop"} and it.watching.step == "off"
    before = len(it.pc.got)
    for _ in range(4):
        await it.watching.tick()
    assert len(it.pc.got) == before


async def test_she_says_obs_is_off_only_once_the_pc_says_so(made, monkeypatch):
    """WG24."""
    it = made({"step": "watching", "game": "Hades"})
    await use(it, "get_ready_to_play")
    assert (await use(it, "stop_watching_play"))["obs"] == "closed"
    monkeypatch.setattr(plugin, "CLOSE_S", 0.05)
    await it.pc.says(step="watching", game="Hades")

    async def deaf(message):
        it.pc.got.append(message)

    monkeypatch.setattr(it.watching._ctx.device, "send", deaf)
    assert "not known" in (await use(it, "stop_watching_play"))["obs"]


def test_a_bare_enough_is_not_offered_as_the_word_that_stops_it(made):
    """WG34: the tool's own text had asked to be called for it."""
    tool = next(t for t in made().ctx.tools if t.__name__ == "stop_watching_play")
    assert 'for "enough"' not in tool.__doc__ and "bare" in tool.__doc__
