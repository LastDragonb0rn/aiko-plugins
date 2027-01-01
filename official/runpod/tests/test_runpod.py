"""The Runpod plugin: what it offers, what it spends, and that it always gives back."""

import base64
import gzip
import importlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
runpod = importlib.import_module("runpod_cloud")
models, rent = runpod.models, runpod.rent
PAGE = runpod.PAGE

CARDS = [
    {"id": "NVIDIA RTX 2000 Ada Generation", "name": "RTX 2000 Ada", "gb": 16, "price": 0.24},
    {"id": "NVIDIA RTX A4000", "name": "RTX A4000", "gb": 16, "price": 0.25},
    {"id": "NVIDIA RTX A5000", "name": "RTX A5000", "gb": 24, "price": 0.27},
    {"id": "NVIDIA RTX 3070", "name": "RTX 3070", "gb": 8, "price": 0.13},
    {"id": "NVIDIA H100", "name": "H100", "gb": 80, "price": 2.9},
]
RUSSIAN = [
    {"id": "gigaam_ml", "part": "hearing", "name": "GigaAM Multilingual v2"},
    {"id": "whisper_v3", "part": "hearing", "name": "Whisper large-v3"},
    {"id": "parakeet_v3", "part": "hearing", "name": "Parakeet"},
    {"id": "teratts", "part": "voice", "name": "TeraTTS v2"},
    {"id": "espeech", "part": "voice", "name": "ESpeech-TTS-1"},
]
ENGLISH = [RUSSIAN[1], RUSSIAN[2], RUSSIAN[3]]


class Gpu:
    def __init__(self):
        self.available, self.rented, self.ended, self.bodies = True, [], [], []
        self.no_cards = None
        self.balance, self.refuse, self.stuck, self.wrong_key = 10.0, {}, False, False
        self.defaults = {
            "cloud": "SECURE",
            "mounts": {},
            "folder": "",
            "heartbeat": "/tmp/beat",
            "watchdog": "print('watch')",
            "max_hours": 4.0,
            "idle_minutes": 30,
        }

    def types(self):
        if self.no_cards:
            raise self.no_cards
        return CARDS

    def account(self):
        if self.wrong_key:
            raise runpod.GpuKeyRefused("401")
        return {"balance": self.balance}

    def create(self, body):
        card = body["gpu"]["id"]
        if card in self.refuse:
            raise RuntimeError(self.refuse[card])
        self.bodies.append(body)
        self.rented.append(card)
        return {"id": f"pod{len(self.rented)}"}

    def terminate(self, pod):
        if self.stuck:
            raise RuntimeError("Runpod DELETE answered 500")
        self.ended.append(pod)

    def set_key(self, key):
        if key == "bad":
            raise runpod.GpuKeyRefused("no")
        self.available = True

    def forget_key(self):
        self.available = False

    @staticmethod
    def proxy_url(pod, port):
        return f"https://{pod}-{port}.proxy.runpod.net"


class Speech:
    def __init__(self):
        self.models, self.talking, self.served = RUSSIAN, 0, None
        self.wanted = {
            "language": "ru",
            "cloned": "aiko",
            "names": {"hearing": "GigaAM v4", "voice": "TeraTTS v2", "brain": "Claude CLI"},
        }

    def speak(self, language, known):
        self.wanted, self.models = {**self.wanted, "language": language}, known

    def serve(self, url, key, *, hearing, voice):
        self.served = (url, hearing, voice)

    def stop(self):
        self.served = None

    def voice_packs(self):
        return b"packs"


class Box:
    """The plugin with a Runpod, a rented computer and a clock of the test's own."""

    def __init__(self, folder):
        self.gpu, self.speech, self.now = Gpu(), Speech(), 1_798_800_000.0
        self.health, self.asked = {"ready": True, "error": ""}, []
        log = SimpleNamespace(info=lambda *_: None, warning=lambda *_: None)
        self.ctx = SimpleNamespace(gpu=self.gpu, speech=self.speech, log=log, data_dir=folder)
        self.rented = self.again()

    def again(self):
        made = runpod.Rented(self.ctx, ask=self.ask, clock=lambda: self.now)
        made.follow = lambda: None  # the tests look by themselves
        return made

    async def ask(self, method, url, key="", body=None):
        self.asked.append((method, url.split("net")[1], body))
        if self.health is None:
            return None
        return {"voices": ["aiko"]} if url.endswith("/voices") else self.health

    async def look(self, minutes=0.0):
        self.now += minutes * 60
        await self.rented.look()

    async def started(self, chosen="quick"):
        await self.rented.call({"op": "set", "name": "set", "value": chosen})
        await self.rented.call({"op": "on"})
        await self.look(5)

    async def server(self):
        return (await self.rented.call({"op": "state"}))["server"]


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


async def test_it_moves_her_there_only_when_the_computer_answers(box):
    """RP3"""
    box.health = None
    await box.started()
    assert box.speech.served is None and (await box.server())["state"] == "starting"
    box.health = {"ready": True}
    await box.look()
    assert box.speech.served == (
        "https://pod1-8000.proxy.runpod.net/v1",
        "gigaam_ml",
        "teratts",
    )
    assert (await box.server())["state"] == "on"
    await box.rented.call({"op": "off"})
    assert box.speech.served is None and box.gpu.ended == ["pod1"]
    spent = (await box.rented.call({"op": "state"}))["spend"]
    assert spent["today"] == pytest.approx(5 / 60 * 0.25)


async def test_it_never_rents_two(box):
    await box.started()
    await box.rented.call({"op": "on"})
    assert box.gpu.rented == ["NVIDIA RTX A4000"]


async def test_only_models_that_know_the_language_are_offered(box):
    """RP4"""
    view = await box.rented.call({"op": "state"})
    assert [s["id"] for s in view["sets"]] == ["quick", "lively", "any", "own"]
    assert "parakeet_v3" not in json.dumps(view["models"])  # the server cannot run it
    box.speech.speak("en", ENGLISH)
    view = await box.rented.call({"op": "state"})
    assert [s["id"] for s in view["sets"]] == ["any", "own"]
    assert view["set"] == "any" and view["pick"] == {"hearing": "whisper_v3", "voice": ""}
    # TeraTTS knows some English, but this server speaks it in Russian only.
    assert view["models"]["voice"] == []


async def test_a_character_without_a_cloned_voice_is_not_offered_one(box):
    box.speech.wanted["cloned"] = ""
    view = await box.rented.call({"op": "state"})
    assert "lively" not in [s["id"] for s in view["sets"]]


async def test_another_language_ends_it_and_says_why(box):
    """RP5"""
    await box.started()
    box.speech.speak("uk", ENGLISH[:2])
    await box.look()
    assert box.speech.served is None and box.gpu.ended == ["pod1"]
    assert await box.server() == {"state": "off", "problem": "language"}


async def test_it_ends_when_nobody_talks_and_at_the_limit(box):
    """RP6"""
    await box.started()
    box.speech.talking = 1
    await box.look(40)
    assert not box.gpu.ended
    box.speech.talking = 0
    await box.look(29)
    assert not box.gpu.ended
    await box.look(2)
    assert box.gpu.ended == ["pod1"]
    await box.started()
    box.speech.talking = 1
    await box.look(4 * 60)
    assert box.gpu.ended == ["pod1", "pod2"]


async def test_the_computer_is_given_back_until_runpod_agrees(box):
    """RP7"""
    await box.started()
    box.gpu.stuck = True
    await box.rented.call({"op": "off"})
    assert (await box.server())["state"] == "stopping"
    box.gpu.stuck = False
    await box.look()
    assert box.gpu.ended == ["pod1"] and (await box.server())["state"] == "off"


async def test_a_restart_finds_the_computer_again(box):
    """RP7"""
    await box.started()
    await box.rented.unload()
    assert box.speech.served is None and not box.gpu.ended
    box.rented = box.again()
    await box.look(1)
    assert box.speech.served and not box.gpu.ended


@pytest.mark.parametrize(
    ("health", "minutes"), [({"ready": False, "error": "packages"}, 1), (None, 26)]
)
async def test_a_start_that_fails_costs_no_more(box, health, minutes):
    """RP8"""
    box.health = None
    await box.started()
    box.health = health
    await box.look(minutes)
    assert box.gpu.ended == ["pod1"]
    assert await box.server() == {"state": "failed", "problem": "start_failed"}


async def test_a_computer_that_falls_silent_sends_her_home_at_once(box):
    """RP8"""
    await box.started()
    box.health = None
    await box.look()
    assert box.speech.served is None and not box.gpu.ended
    await box.look(2)
    assert box.gpu.ended == ["pod1"] and (await box.server())["problem"] == "lost"


@pytest.mark.parametrize(
    ("break_it", "problem"),
    [
        (lambda g: setattr(g, "balance", 0.1), "no_money"),
        (lambda g: setattr(g, "wrong_key", True), "bad_key"),
        (
            lambda g: setattr(
                g, "refuse", {c["id"]: "There are no longer any instances available" for c in CARDS}
            ),
            "no_gpu",
        ),
        (lambda g: setattr(g, "refuse", {c["id"]: "timed out" for c in CARDS}), "offline"),
    ],
)
async def test_what_went_wrong_is_said_and_nothing_is_rented(box, break_it, problem):
    """RP2"""
    break_it(box.gpu)
    await box.rented.call({"op": "on"})
    assert not box.gpu.rented
    assert await box.server() == {"state": "failed", "problem": problem}


async def test_a_key_that_stopped_working_is_not_called_offline(box):
    """RP2: Runpod refuses the list of cards, while the balance only comes back empty."""
    box.gpu.no_cards, box.gpu.balance = runpod.GpuKeyRefused("401"), None
    await box.rented.call({"op": "on"})
    assert await box.server() == {"state": "failed", "problem": "bad_key"}


async def test_a_busy_card_is_replaced_only_by_one_that_costs_no_more(box):
    box.gpu.refuse = {"NVIDIA RTX A4000": "no instances available"}
    await box.started()
    assert box.gpu.rented == ["NVIDIA RTX 2000 Ada Generation"]


async def test_the_key_is_checked_kept_by_aiko_and_never_shown(box):
    """RP1"""
    box.gpu.available = False
    assert (await box.rented.call({"op": "state"}))["key"] is False
    assert (await box.rented.call({"op": "key", "key": "bad"}))["problem"] == "bad_key"
    view = await box.rented.call({"op": "key", "key": "rpa_secret"})
    assert view["key"] is True and view["problem"] == ""
    assert "rpa_secret" not in json.dumps(view)
    assert all("rpa_secret" not in f.read_text() for f in box.ctx.data_dir.iterdir())
    await box.started()
    assert (await box.rented.call({"op": "forget"}))["problem"] == "busy"
    await box.rented.call({"op": "off"})
    assert (await box.rented.call({"op": "forget"}))["key"] is False


async def test_a_visitor_turns_it_on_only_if_allowed(box):
    """RP9"""
    await box.rented.visitor()
    assert not box.gpu.rented
    await box.rented.call({"op": "set", "name": "auto", "value": True})
    box.gpu.balance = 0.0
    await box.rented.visitor()
    box.gpu.balance = 10.0
    await box.rented.visitor()  # it has just failed: not again so soon
    assert not box.gpu.rented
    box.now += 16 * 60
    await box.rented.visitor()
    assert box.gpu.rented


async def test_her_cloned_voice_is_sent_before_she_speaks_there(box):
    await box.started("lively")
    assert ("POST", "/v1/voices", b"packs") in box.asked
    assert box.speech.served[2] == "espeech"


async def test_own_set_and_limits(box):
    """RP4"""
    for name, value in (("set", "own"), ("hearing", "whisper_v3"), ("gpu", CARDS[2]["id"])):
        view = await box.rented.call({"op": "set", "name": name, "value": value})
    assert view["pick"] == {"hearing": "whisper_v3", "voice": ""}
    assert view["gpu"] == CARDS[2]["id"]
    assert {c["id"] for c in view["gpus"]} == {c["id"] for c in CARDS[:3]}
    assert (view["idle"], view["max_hours"]) == (30, 4)  # as Aiko's settings said
    view = await box.rented.call({"op": "set", "name": "idle", "value": "10"})
    assert view["idle"] == 10
    view = await box.rented.call({"op": "set", "name": "idle", "value": "9999"})
    assert view["idle"] == 10


def test_the_request_carries_the_open_server_and_nothing_of_the_person(box):
    """RP10"""
    body = rent.body("gigaam_ml", "espeech", "k", "card", 4, box.gpu.defaults)
    script = body["cmd"][2]
    sent = [
        gzip.decompress(base64.b64decode(b)).decode()
        for b in re.findall(r"^echo (\S+) \| base64", script, re.M)
    ]
    assert "print('watch')" in sent
    assert any("class ESpeech" in s for s in sent)
    assert any("torch==" in s and "f5-tts==" in s for s in sent)
    assert not any("companion" in s for s in sent)
    assert body["env"]["AIKO_LIMIT"] == str(4 * 3600)
    assert set(body["env"]) == {
        "HEARING", "VOICE", "SPEECH_KEY", "AIKO_HEARTBEAT", "AIKO_GRACE", "AIKO_LIMIT",
    }  # fmt: skip
    assert len(json.dumps(body)) < 32_000


def test_every_model_has_its_engine_and_its_packages():
    server = (rent.POD / "server.py").read_text("utf-8")
    assert set(re.findall(r'^    "(\w+)": lambda', server, re.M)) == set(models.RUNS)
    for name in set(models.RUNS.values()):
        lines = (rent.POD / f"{name}.txt").read_text("utf-8").split()
        assert lines and all("==" in line for line in lines), name
    pins = {}
    for file in rent.POD.glob("*.txt"):
        for line in file.read_text("utf-8").split():
            package, version = line.split("==")
            assert pins.setdefault(package, version) == version, package


def test_the_page_says_everything_in_every_language():
    """RP11"""
    words = PAGE[PAGE.index("const T = {") : PAGE.index("const LINKS")]
    blocks = re.split(r"\n    (en|uk|ru|es|ja): \{", words)[1:]
    said = {
        lang: set(re.findall(r"""(?:^|[ ,{])(\w+): ['"]""", text))
        for lang, text in zip(blocks[::2], blocks[1::2], strict=True)
    }
    assert set(said) == set(runpod.TITLE) == {"en", "uk", "ru", "es", "ja"}
    assert all(keys == said["en"] for keys in said.values())
    problems = {
        "bad_key", "no_money", "no_gpu", "offline", "start_failed", "language", "lost",
        "nothing_chosen", "busy",
    }  # fmt: skip
    assert problems <= said["en"]


def test_it_registers_with_aiko():
    from aiko.sdk import PluginConfig, PluginContext

    claimed = []
    backend = SimpleNamespace(claim=claimed.extend, on_visitor=lambda _: None)
    services = SimpleNamespace(
        gpu=lambda _: Gpu(), speech=lambda _: __import__("aiko.sdk").sdk.SpeechPlace(backend)
    )
    ctx = PluginContext(
        plugin_id="runpod",
        config=PluginConfig(),
        permissions={"gpu": ["runpod", "account"], "speech": ["serve"]},
    )
    ctx._services = services
    runpod.register(ctx)
    assert claimed == ["hearing", "voice"] and set(ctx.apps) == {"card"}
