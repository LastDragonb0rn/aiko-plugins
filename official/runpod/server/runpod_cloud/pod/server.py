"""A small speech server for a rented computer: it hears and speaks, nothing else.

It talks the OpenAI audio API, so any program that knows that API can use it:

- `POST /v1/audio/transcriptions` with a WAV `file`: `{"text": ...}`.
- `POST /v1/audio/speech` with `{input, voice, speed, sample_rate, emotion}`:
  raw 16-bit mono PCM, sent as it is made.
- `POST /v1/voices`: a gzipped tar of `<name>/voice.yaml` and clips, the
  voices a cloning model speaks in. Kept only on this computer, which is
  deleted when it is turned off.
- `POST /alive`: whoever rents this computer still wants it.
- `GET /health`: open; whether the models are ready, and what went wrong.

Everything else needs the key this run was started with. What to run comes in
the environment: HEARING and VOICE name an engine of `ENGINES`, or nothing.
The models come from Hugging Face, from their authors' own pages, each under
its own licence (see the plugin's README).
"""

from __future__ import annotations

import asyncio
import hmac
import io
import os
import re
import tarfile
import tempfile
import threading
import time
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

MAX_TEXT = 4096
MAX_AUDIO = 60 * 1024 * 1024
MAX_PACKS = 200 * 1024 * 1024


def cuda() -> bool:
    import ctranslate2

    return ctranslate2.get_cuda_device_count() > 0


# ---- hearing ------------------------------------------------------------------


def heard(audio: bytes) -> np.ndarray:
    """A sound file as one channel at 16 kHz, what every model here listens to."""
    import soundfile as sf
    import soxr

    sound, rate = sf.read(io.BytesIO(audio), dtype="float32", always_2d=True)
    return np.ascontiguousarray(soxr.resample(sound.mean(axis=1), rate, 16000))


class Whisper:
    """faster-whisper: many languages."""

    def __init__(self, model: str) -> None:
        from faster_whisper import WhisperModel

        on_card = cuda()
        self._model = WhisperModel(
            model,
            device="cuda" if on_card else "cpu",
            compute_type="float16" if on_card else "int8",
        )

    def hear(self, audio: bytes, language: str | None) -> str:
        pieces, _ = self._model.transcribe(heard(audio), language=language, beam_size=5)
        # Whisper makes words up in noise; it says itself when it doubts there was speech.
        return " ".join(p.text.strip() for p in pieces if p.no_speech_prob < 0.5)


class GigaAM:
    """GigaAM: Russian, small and fast."""

    def __init__(self, model: str, revision: str, language: str | None) -> None:
        import torch
        from transformers import AutoModel

        on_card = torch.cuda.is_available()
        self._language = language
        self._model = AutoModel.from_pretrained(
            model,
            revision=revision,
            trust_remote_code=True,
            device="cuda" if on_card else "cpu",
            fp16_encoder=on_card,
        ).eval()

    def hear(self, audio: bytes, language: str | None) -> str:
        # Its own reader wants a file and ffmpeg; these are the steps after it.
        import torch

        mono = heard(audio)
        inner, said = self._model.model, []
        device = next(inner.parameters()).device
        with torch.inference_mode():
            # The longest phrase it takes at once is 30 s.
            for start in range(0, len(mono), 29 * 16000):
                piece = np.ascontiguousarray(mono[start : start + 29 * 16000])
                if len(piece) < 1600:
                    continue
                wav = torch.from_numpy(piece).to(device).unsqueeze(0)
                lengths = torch.full([1], wav.shape[-1], device=device)
                encoded, sizes = inner.forward(wav, lengths, self._language)
                words = inner._decode(encoded, sizes, lengths, False)
                said.append(words["e2e"][0][0].strip())
        return " ".join(t for t in said if t)


# ---- voice --------------------------------------------------------------------


class TeraTTS:
    """TeraTTS v2: ready voices, on the processor."""

    rate = 44100
    # A voice blended from two of the model's own, by weight, and its pace.
    BLENDS = {"ru_f3": ({"eng_f3": 0.5, "eng_f5": 0.5}, 0.85)}

    def __init__(self, model: str, revision: str) -> None:
        from transformers import AutoModel

        self._model = AutoModel.from_pretrained(
            model,
            revision=revision,
            trust_remote_code=True,
            provider="CPUExecutionProvider",
            threads=min(8, os.cpu_count() or 4),
        )
        styles = Path(self._model.runtime.release) / "styles"
        for name, (parts, _) in self.BLENDS.items():
            (styles / name).mkdir(exist_ok=True)
            for file in ("style_ttl.npy", "style_dp.npy"):
                made = sum(np.load(styles / p / file) * w for p, w in parts.items())
                np.save(styles / name / file, np.asarray(made, dtype=np.float32))
        self.voices = sorted(p.name for p in styles.iterdir() if p.is_dir())

    def say(self, text: str, voice: str, speed: float, emotion: str) -> Iterator[np.ndarray]:
        pace = self.BLENDS.get(voice, ({}, 1.0))[1]
        yield from self._model.generate_speech_stream(
            f"<ru>{text}</ru>", voice=voice, duration_scale=pace / speed, guidance=3.0
        )


class ESpeech:
    """ESpeech-TTS-1 (F5-TTS in Russian): speaks in a voice cloned from clips."""

    rate = 24000
    SHAPE = {
        "dim": 1024,
        "depth": 22,
        "heads": 16,
        "ff_mult": 2,
        "text_dim": 512,
        "conv_layers": 4,
    }

    def __init__(self, model: str) -> None:
        import torch
        from f5_tts.infer import utils_infer as f5
        from f5_tts.model import DiT
        from huggingface_hub import hf_hub_download
        from ruaccent import RUAccent

        self._f5 = f5
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._model = f5.load_model(
            DiT,
            self.SHAPE,
            hf_hub_download(model, "espeech_tts_256k.pt"),
            vocab_file=hf_hub_download(model, "vocab.txt"),
            device=self._device,
        )
        self._vocoder = f5.load_vocoder(device=self._device)
        self._accent = RUAccent()
        self._accent.load(omograph_model_size="turbo3.1", use_dictionary=True)
        self._packs: dict[str, dict[str, Any]] = {}
        self._clips: dict[Path, tuple[Any, int, str]] = {}
        self.voices: list[str] = []

    def learn(self, folder: Path) -> list[str]:
        """Take every `<folder>/<name>/voice.yaml`; the names it can speak in now."""
        import yaml

        for file in sorted(folder.glob("*/voice.yaml")):
            pack = yaml.safe_load(file.read_text(encoding="utf-8")) or {}
            clips = {"": pack.get("neutral"), **(pack.get("emotions") or {})}
            clips = {
                k: {**c, "file": file.parent / Path(str(c["audio"])).name}
                for k, c in clips.items()
                if c
            }
            clips = {k: c for k, c in clips.items() if c["file"].is_file()}
            if "" in clips:
                self._packs[file.parent.name] = {
                    "gain": float(pack.get("gain", 1)),
                    "clips": clips,
                }
        self.voices = sorted(self._packs)
        return self.voices

    def _marked(self, text: str) -> str:
        return text if "+" in text else self._accent.process_all(text)

    def _clip(self, clip: dict[str, Any]) -> tuple[Any, int, str]:
        import soundfile as sf
        import torch

        if clip["file"] not in self._clips:
            sound, rate = sf.read(str(clip["file"]), dtype="float32", always_2d=True)
            words = self._marked(str(clip["text"]).strip()) + " "
            self._clips[clip["file"]] = (
                torch.from_numpy(sound.mean(axis=1)).unsqueeze(0),
                rate,
                words,
            )
        return self._clips[clip["file"]]

    def say(self, text: str, voice: str, speed: float, emotion: str) -> Iterator[np.ndarray]:
        pack = self._packs[voice]
        clip = pack["clips"].get(emotion) or pack["clips"][""]
        sound, rate, words = self._clip(clip)
        gain = pack["gain"] * float(clip.get("gain", 1))
        for piece in sentences(self._marked(" ".join(text.split()))):
            made, _, _ = next(
                self._f5.infer_batch_process(
                    (sound, rate),
                    words,
                    [piece],
                    self._model,
                    self._vocoder,
                    progress=None,
                    speed=0.95 * speed,
                    device=self._device,
                )
            )
            yield np.asarray(made, dtype=np.float32) * gain


def sentences(text: str, longest: int = 220) -> list[str]:
    """`text` cut at the ends of sentences into pieces of about `longest` letters."""
    pieces: list[str] = []
    for sentence in re.split(r"(?<=[.!?…])\s+", text):
        if pieces and len(pieces[-1]) + len(sentence) < longest:
            pieces[-1] += " " + sentence
        else:
            pieces.append(sentence)
    return pieces


#: What HEARING and VOICE may name: the plugin's `models.py` lists the same ids.
ENGINES: dict[str, Any] = {
    "gigaam_v4": lambda: GigaAM(
        "ai-sage/GigaAM-v4", "9fe3ebf50c9e0cce5eed60d546938632238b6a96", None
    ),
    "gigaam_ml": lambda: GigaAM(
        "ai-sage/GigaAM-Multilingual-v2",
        "c21483b5e185ff32f6fb2e2c801f92f4e7fbfee8",
        "ru",
    ),
    "whisper_turbo": lambda: Whisper("mobiuslabsgmbh/faster-whisper-large-v3-turbo"),
    "whisper_v3": lambda: Whisper("Systran/faster-whisper-large-v3"),
    "teratts": lambda: TeraTTS("TeraSpace/TeraTTSv2", "4c3bf2eb99c148cb657af10bd3bf717befb714c8"),
    "espeech": lambda: ESpeech("ESpeech/ESpeech-TTS-1_SFT-256K"),
}


# ---- the server -----------------------------------------------------------------


class Say(BaseModel):
    input: str = Field(min_length=1, max_length=MAX_TEXT)
    voice: str = ""
    speed: float = Field(1.0, ge=0.25, le=4.0)
    sample_rate: int = Field(24000, ge=8000, le=48000)
    emotion: str = Field("", max_length=32)


def patiently(load: Any, tries: int = 5, wait: float = 20.0) -> Any:
    """Load a model; Hugging Face turns a busy address away for a while, so ask again."""
    for attempt in range(1, tries + 1):
        try:
            return load()
        except OSError as e:
            if attempt == tries:
                raise
            print(f"try {attempt}: {type(e).__name__}: {e}"[:300], flush=True)
            time.sleep(wait * attempt)


class Running:
    """The two models, loaded behind the server so it can say how far it is."""

    def __init__(self, hearing: str, voice: str, engines: dict[str, Any] | None = None) -> None:
        self.hearing_name, self.voice_name = hearing, voice
        self.hearing: Any = None
        self.voice: Any = None
        self.ready = False
        self.error = ""
        self.lock = asyncio.Lock()
        self.ears = threading.Lock()
        self._engines = engines or ENGINES

    def load(self) -> None:
        started = time.monotonic()
        try:
            if self.hearing_name:
                self.hearing = patiently(self._engines[self.hearing_name])
            if self.voice_name:
                self.voice = patiently(self._engines[self.voice_name])
            self.ready = True
            print(f"ready in {time.monotonic() - started:.0f} s", flush=True)
        except Exception as e:  # noqa: BLE001 - said on /health, where the plugin reads it
            self.error = f"{type(e).__name__}: {e}"[:300]
            print(f"failed: {self.error}", flush=True)


def pcm(sound: np.ndarray) -> bytes:
    """16-bit samples; what is louder than full scale is bent down, not cut flat."""
    loud = np.abs(sound) > 0.85
    if loud.any():
        sound = sound.copy()
        over = (np.abs(sound[loud]) - 0.85) / 0.15
        sound[loud] = np.sign(sound[loud]) * (0.85 + 0.15 * np.tanh(over))
    return (sound * 32767).astype("<i2").tobytes()


def create_app(running: Running, key: str) -> FastAPI:
    app = FastAPI(title="Speech server", docs_url=None, redoc_url=None, openapi_url=None)

    async def allowed(authorization: str = Header(default="")) -> None:
        given = authorization.removeprefix("Bearer ").strip()
        if not key or not hmac.compare_digest(given.encode(), key.encode()):
            raise HTTPException(401, "wrong key")

    def part(name: str) -> Any:
        if not running.ready:
            raise HTTPException(503, "not ready yet")
        found = getattr(running, name)
        if found is None:
            raise HTTPException(404, f"no {name} here")
        return found

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "ready": running.ready,
            "error": running.error,
            "hearing": running.hearing_name,
            "voice": running.voice_name,
        }

    @app.post("/alive", dependencies=[Depends(allowed)])
    async def alive() -> dict[str, bool]:
        # The watchdog ends this computer when nobody has asked for a while.
        if beat := os.environ.get("AIKO_HEARTBEAT"):
            Path(beat).touch()
        return {"ready": running.ready}

    @app.post("/v1/audio/transcriptions", dependencies=[Depends(allowed)])
    async def hear(
        file: UploadFile = File(...), language: str | None = Form(None)
    ) -> dict[str, str]:
        ears = part("hearing")
        audio = await file.read(MAX_AUDIO + 1)
        if len(audio) > MAX_AUDIO:
            raise HTTPException(413, "too long")

        def run() -> str:
            with running.ears:
                return ears.hear(audio, language or None)

        try:
            return {"text": (await asyncio.to_thread(run)).strip()}
        except Exception as e:
            print(f"could not hear: {e!r}", flush=True)
            raise HTTPException(400, "could not read that audio") from e

    @app.post("/v1/audio/speech", dependencies=[Depends(allowed)])
    async def say(ask: Say) -> StreamingResponse:
        voice = part("voice")
        if ask.voice not in voice.voices:
            raise HTTPException(
                400, f"No voice '{ask.voice}'; available: {', '.join(voice.voices)}."
            )
        return StreamingResponse(
            speak(voice, ask, running.lock),
            media_type="audio/pcm",
            headers={"X-Sample-Rate": str(ask.sample_rate)},
        )

    @app.post("/v1/voices", dependencies=[Depends(allowed)])
    async def voices(request: Request) -> dict[str, list[str]]:
        voice = part("voice")
        if not hasattr(voice, "learn"):
            return {"voices": voice.voices}
        packed = await request.body()
        if len(packed) > MAX_PACKS:
            raise HTTPException(413, "too much")
        folder = Path(tempfile.mkdtemp(prefix="voices-"))
        try:
            with tarfile.open(fileobj=io.BytesIO(packed), mode="r:gz") as tar:
                tar.extractall(folder, filter="data")
        except (tarfile.TarError, OSError, EOFError) as e:
            raise HTTPException(400, "not a pack of voices") from e
        return {"voices": await asyncio.to_thread(voice.learn, folder)}

    return app


async def speak(voice: Any, ask: Say, lock: asyncio.Lock) -> AsyncIterator[bytes]:
    """The speech, piece by piece; a caller who hangs up stops it at the next piece."""
    import soxr

    async with lock:
        made = voice.say(ask.input, ask.voice, ask.speed, ask.emotion)
        turn = soxr.ResampleStream(voice.rate, ask.sample_rate, 1, dtype="float32")
        while True:
            piece = await asyncio.to_thread(next, made, None)
            last = piece is None
            sound = np.zeros(0, np.float32) if last else np.asarray(piece, np.float32)
            if out := pcm(turn.resample_chunk(sound, last=last)):
                yield out
            if last:
                return


def main() -> None:
    import uvicorn

    running = Running(os.environ.get("HEARING", ""), os.environ.get("VOICE", ""))
    threading.Thread(target=running.load, daemon=True).start()
    app = create_app(running, os.environ["SPEECH_KEY"])
    uvicorn.run(app, host="0.0.0.0", port=8000, access_log=False)


if __name__ == "__main__":
    main()
