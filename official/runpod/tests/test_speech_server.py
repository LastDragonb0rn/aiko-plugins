"""The open server on the rented computer, with made-up models."""

import importlib.util
import io
import tarfile
import time
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("fastapi")
FILE = Path(__file__).resolve().parents[1] / "server" / "runpod_cloud" / "pod" / "server.py"
_spec = importlib.util.spec_from_file_location("runpod_speech_server", FILE)
server = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(server)
KEY = {"Authorization": "Bearer k"}


class Ears:
    def hear(self, audio, language):
        if audio == b"noise":
            raise ValueError("not a sound")
        return f" {language} {len(audio)} "


class Voice:
    rate = 24000

    def __init__(self):
        self.voices = ["one"]

    def say(self, text, voice, speed, emotion):
        yield np.full(2400, 0.5, np.float32)
        yield np.full(2400, 2.0, np.float32)

    def learn(self, folder):
        self.voices = sorted(p.parent.name for p in folder.glob("*/voice.yaml"))
        return self.voices


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    running = server.Running("ears", "voice", {"ears": Ears, "voice": Voice})
    client = TestClient(server.create_app(running, "k"))
    client.running = running
    return client


def test_nothing_without_the_key_and_nothing_before_it_is_ready(client):
    assert client.get("/health").json()["ready"] is False
    for path in ("/alive", "/v1/audio/speech", "/v1/audio/transcriptions", "/v1/voices"):
        assert client.post(path).status_code == 401
        assert client.post(path, headers={"Authorization": "Bearer x"}).status_code == 401
    say = {"input": "hi", "voice": "one"}
    assert client.post("/v1/audio/speech", json=say, headers=KEY).status_code == 503


def test_it_hears_and_speaks(client):
    client.running.load()
    heard = client.post(
        "/v1/audio/transcriptions",
        files={"file": ("a.wav", b"12345")},
        data={"language": "uk"},
        headers=KEY,
    )
    assert heard.json() == {"text": "uk 5"}
    bad = client.post("/v1/audio/transcriptions", files={"file": ("a", b"noise")}, headers=KEY)
    assert bad.status_code == 400
    say = {"input": "hi", "voice": "one", "sample_rate": 16000}
    said = client.post("/v1/audio/speech", json=say, headers=KEY)
    sound = np.frombuffer(said.content, "<i2")
    assert len(sound) == pytest.approx(3200, abs=4)
    assert sound.max() <= 32767 and sound.min() > -3000  # too loud is bent, not wrapped
    wrong = client.post("/v1/audio/speech", json={**say, "voice": "two"}, headers=KEY)
    assert wrong.json()["detail"] == "No voice 'two'; available: one."


def test_it_learns_voices_and_keeps_to_its_folder(client, tmp_path):
    client.running.load()

    def pack(name):
        out = io.BytesIO()
        with tarfile.open(fileobj=out, mode="w:gz") as tar:
            info = tarfile.TarInfo(name)
            info.size = 2
            tar.addfile(info, io.BytesIO(b"{}"))
        return out.getvalue()

    learned = client.post("/v1/voices", content=pack("aiko/voice.yaml"), headers=KEY)
    assert learned.json() == {"voices": ["aiko"]}
    for bad in (pack("../../evil"), b"junk"):
        assert client.post("/v1/voices", content=bad, headers=KEY).status_code == 400


def test_the_watchdog_hears_that_it_is_still_wanted(client, tmp_path, monkeypatch):
    beat = tmp_path / "beat"
    monkeypatch.setenv("AIKO_HEARTBEAT", str(beat))
    client.post("/alive", headers=KEY)
    assert time.time() - beat.stat().st_mtime < 5


def test_a_model_that_does_not_load_is_said(monkeypatch):
    monkeypatch.setattr(server.time, "sleep", lambda _: None)
    tries = []

    def busy():
        tries.append(1)
        if len(tries) < 3:
            raise OSError("429")
        return Ears()

    running = server.Running("ears", "", {"ears": busy})
    running.load()
    assert running.ready and len(tries) == 3

    def broken():
        raise ValueError("no")

    running = server.Running("ears", "", {"ears": broken})
    running.load()
    assert not running.ready and running.error == "ValueError: no"
