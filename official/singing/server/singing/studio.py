"""Sing a song in her voice: the program that does the work.

The plugin never imports this file. It runs as a program of its own, in the
studio's own Python environment (`studio_setup.py`), at the lowest
priority, so that half an hour of heavy work never holds up a conversation
and its packages never meet Core's:

    <studio>/venv/bin/python -I studio.py --studio <studio> --work <folder> \\
        --prompt neutral.flac --out aiko.mp3 --device cpu --threads 4

`<work>/source.wav` is the song. Three steps, each kept in `<work>`, so a
song cut off by a restart goes on from the last one finished:

1. split: every voice out of the mix (KimberleyJSN/melbandroformer, MIT);
2. sing: the voice sung again in hers, note for note and in the same time
   (SoulX-Singer SVC, Apache-2.0), moved by whole octaves only, or she would
   be out of the song's key;
3. mix: her voice over the music, as loud as the original singer at every
   moment.

It prints one JSON object a line: `{"step": "sing", "done": 0.4}` with the
share of the whole work done, at the end `{"finished": true, ...}`, or
`{"error": "no_voice"}`.
"""

from __future__ import annotations

import argparse
import contextlib
import gc
import json
import math
import os
import sys
import time
from pathlib import Path

RATE = 44100
SING_RATE = 24000
# The split hears 8 seconds at a time, each moment twice.
CHUNK = 8 * RATE
STEPS = 16
GUIDANCE = 3.0
# Less than this much singing in the whole song: nothing to sing after.
MIN_SUNG_S = 5.0
# What the work costs on a processor, for one number that goes up evenly.
SHARES = {"split": (0.0, 0.35), "sing": (0.35, 0.97), "mix": (0.97, 1.0)}
# A video card smaller than this cannot hold the singing model.
MIN_CUDA_GB = 3.5


class StudioError(Exception):
    """The song cannot be sung; the message is a code the plugin knows."""


def say(**fields) -> None:
    print(json.dumps(fields), file=sys.__stdout__, flush=True)


def progress(step: str, share: float) -> None:
    start, end = SHARES[step]
    say(step=step, done=round(start + (end - start) * min(1.0, share), 3))


def octaves(singer_hz: float, hers_hz: float) -> int:
    """The shift, in semitones, that brings a singer to her range: whole octaves."""
    return 12 * round(math.log2(hers_hz / singer_hz))


# ---- 1. split ---------------------------------------------------------------

# The model's shape, from its published config
# (ZFTurbo/Music-Source-Separation-Training, config_vocals_mel_band_roformer_kj).
SPLIT_MODEL = {
    "dim": 384,
    "depth": 6,
    "stereo": True,
    "num_stems": 1,
    "time_transformer_depth": 1,
    "freq_transformer_depth": 1,
    "num_bands": 60,
    "dim_head": 64,
    "heads": 8,
    "attn_dropout": 0,
    "ff_dropout": 0,
    "flash_attn": True,
    "dim_freqs_in": 1025,
    "sample_rate": RATE,
    "stft_n_fft": 2048,
    "stft_hop_length": 441,
    "stft_win_length": 2048,
    "stft_normalized": False,
    "mask_estimator_depth": 2,
}


def split(source, models: Path, device: str):
    """The voices of a stereo mix (2, samples), lead and backing together."""
    import torch
    from bs_roformer.mel_band_roformer import MelBandRoformer

    model = MelBandRoformer(**SPLIT_MODEL)
    state = torch.load(models / "split.ckpt", map_location="cpu", weights_only=True)
    model.load_state_dict(state.get("state_dict", state))
    model.eval().to(device)

    step, fade = CHUNK // 2, CHUNK // 10
    edge = CHUNK - step
    song = torch.nn.functional.pad(torch.from_numpy(source), (edge, edge), mode="reflect")
    total = song.shape[-1]
    ramp = torch.linspace(0, 1, fade)
    voices, weight = torch.zeros_like(song), torch.zeros(total)
    starts = range(0, total, step)
    with torch.inference_mode():
        for number, start in enumerate(starts):
            piece = song[:, start : start + CHUNK]
            length = piece.shape[-1]
            piece = torch.nn.functional.pad(piece, (0, CHUNK - length)).to(device)
            with torch.autocast("cuda", enabled=device == "cuda"):
                heard = model(piece[None])
            heard = heard.reshape(2, -1)[:, :length].float().cpu()
            window = torch.ones(CHUNK)
            if number:
                window[:fade] = ramp
            if start + step < total:
                window[-fade:] = ramp.flip(0)
            voices[:, start : start + length] += heard * window[:length]
            weight[start : start + length] += window[:length]
            progress("split", (number + 1) / len(starts))
    return (voices / weight.clamp(min=1e-6))[:, edge:-edge].numpy()


# ---- 2. sing ----------------------------------------------------------------


class _Counter:
    """How far the singing is: stands in for tqdm in the model's loop over the pieces.

    A piece is up to 30 seconds of the song and takes ten minutes on a processor, so
    the steps inside it count too: `step` is a hook on the network each step runs
    twice. A song shorter than that has one piece and no loop.
    """

    piece, pieces, runs = 0, 1, 0

    def __init__(self, items, **_):
        self.items = list(items)
        _Counter.pieces = len(self.items)

    def __iter__(self):
        for number, item in enumerate(self.items):
            _Counter.piece, _Counter.runs = number, 0
            yield item
            progress("sing", (number + 1) / len(self.items))

    @classmethod
    def step(cls, *_) -> None:
        cls.runs += 1
        progress("sing", (cls.piece + min(1.0, cls.runs / (2 * STEPS))) / cls.pieces)


def sing(voices: Path, prompt: Path, models: Path, source: Path, device: str):
    """The song's voice sung in the voice of `prompt`; the sound and the shift used."""
    import librosa
    import torch
    from omegaconf import OmegaConf
    from soulxsinger.models import soulxsinger_svc

    sys.path.insert(0, str(source / "preprocess" / "tools"))
    from f0_extraction import F0Extractor

    def sound(path: Path):
        wave = librosa.load(path, sr=SING_RATE, mono=True)[0]
        return torch.from_numpy(wave)[None].to(device)

    notes = F0Extractor(str(models / "notes.pt"), device=device, verbose=False, max_duration=3600)

    def pitch(path: Path):
        return torch.from_numpy(notes.process(str(path))).float()[None].to(device)

    hers, her_pitch = sound(prompt), pitch(prompt)
    song, song_pitch = sound(voices), pitch(voices)
    del notes
    sung = song_pitch[song_pitch > 0]
    if len(sung) * 480 / SING_RATE < MIN_SUNG_S:
        raise StudioError("no_voice")
    shift = octaves(float(sung.median()), float(her_pitch[her_pitch > 0].median()))

    config = OmegaConf.load(source / "soulxsinger" / "config" / "soulxsinger.yaml")
    model = soulxsinger_svc.SoulXSingerSVC(config)
    state = torch.load(models / "sing.pt", map_location="cpu", weights_only=True, mmap=True)
    model.load_state_dict(state["state_dict"])
    del state
    half = device == "cuda"
    if half:
        model.half()
        model.mel.float()
        model.whisper_encoder.model.float()
    model.eval().to(device)
    soulxsinger_svc.tqdm = _Counter
    model.cfm_decoder.model.diff_estimator.register_forward_hook(_Counter.step)
    torch.manual_seed(1)
    with torch.inference_mode():
        out, _ = model.infer(
            hers,
            song,
            her_pitch,
            song_pitch,
            pitch_shift=shift,
            n_steps=STEPS,
            cfg=GUIDANCE,
            use_fp16=half,
        )
    return out.squeeze().float().cpu().numpy(), shift


# ---- 3. mix -----------------------------------------------------------------

HOP = RATE // 100


def _heard(sound):
    """BS.1770 weighting: what the ear makes of the loudness, at 44.1 kHz."""
    from scipy.signal import lfilter

    shelf = lfilter([1.5308412, -2.6509800, 1.1690790], [1, -1.6636551, 0.7125954], sound)
    return lfilter([1, -2, 1], [1, -1.9891696, 0.9891990], shelf)


def _loudness(sound, over_ms: int = 300):
    """Loudness in dB every 10 ms."""
    import numpy as np
    from scipy.ndimage import gaussian_filter1d

    power = np.mean(_heard(sound) ** 2, axis=0)
    power = np.add.reduceat(power, np.arange(0, power.size, HOP)) / HOP
    return 10 * np.log10(gaussian_filter1d(power, over_ms / 25) + 1e-9)


def mix(source, voices, hers):
    """Her voice over the song's music, all (2, samples) at RATE.

    Her loudness follows the original singer's moment by moment, she is
    silent where they are, and the whole is as loud as the original.
    """
    import numpy as np
    from scipy.ndimage import gaussian_filter1d
    from scipy.signal import butter, fftconvolve, sosfilt

    size = min(source.shape[1], voices.shape[1], hers.shape[1])
    source, voices, hers = source[:, :size], voices[:, :size], hers[:, :size]
    music = source - voices
    hers = sosfilt(butter(2, 130, "hp", fs=RATE, output="sos"), hers)
    theirs, own = _loudness(voices), _loudness(hers)
    singing = theirs > theirs.max() - 30
    gain = np.where(
        singing, np.clip(theirs - own, -30, 12), np.minimum(0, theirs - own).clip(-40, 0)
    )
    gain = gaussian_filter1d(gain, 8)
    hers = hers * 10 ** (np.interp(np.arange(size), np.arange(gain.size) * HOP, gain) / 20)
    # A small room, as the original's voice has, so she stands in the music.
    noise = np.random.default_rng(1)
    fall = np.exp(-np.arange(int(0.9 * RATE)) / RATE / 0.16)
    room = noise.standard_normal((2, fall.size)) * fall
    room = sosfilt(butter(2, [300, 6000], "bp", fs=RATE, output="sos"), room)
    room /= np.sqrt((room**2).sum(1, keepdims=True))
    late = np.zeros(int(0.02 * RATE))
    echo = np.stack([fftconvolve(hers[c], np.r_[late, room[c]])[:size] for c in (0, 1)])
    out = music + hers + 0.16 * echo
    out *= np.sqrt(np.mean(_heard(source) ** 2) / (np.mean(_heard(out) ** 2) + 1e-12))
    peak = np.abs(out).max()
    if peak > 1.4:
        return out * 0.97 / peak
    return np.tanh(out / 0.97) * 0.97 if peak > 0.97 else out


# ---- the work ---------------------------------------------------------------


def _write(path: Path, sound, rate: int, **how) -> None:
    """Write whole or not at all: a half-written file must not pass for a finished step."""
    import soundfile

    part = path.with_name(f"part-{path.name}")
    soundfile.write(part, sound.T, rate, **how)
    part.replace(path)


def _device(wanted: str) -> str:
    import torch

    if wanted == "cpu" or not torch.cuda.is_available():
        return "cpu"
    total = torch.cuda.get_device_properties(0).total_memory / 1024**3
    return "cuda" if total >= MIN_CUDA_GB else "cpu"


def _on(device: str, step: str, do):
    """`do(device)`, on the processor when the video card has no room for it."""
    import torch

    began = time.monotonic()
    try:
        result = do(device)
    except torch.cuda.OutOfMemoryError:
        say(step=step, note="the video card is full: on the processor instead")
        gc.collect()
        torch.cuda.empty_cache()
        device = "cpu"
        result = do(device)
    gc.collect()
    if device == "cuda":
        torch.cuda.empty_cache()
    say(step=step, device=device, seconds=round(time.monotonic() - began))
    return result


def make(studio: Path, work: Path, prompt: Path, out: Path, device: str, threads: int) -> dict:
    import librosa
    import numpy as np
    import soundfile
    import torch

    torch.set_num_threads(threads)
    models, source = studio / "models", studio / "source"
    sys.path[:0] = [
        str(source),
        str(source / "preprocess" / "tools" / "vocal_separation" / "modules"),
    ]
    device = _device(device)

    def stereo(path: Path):
        sound = librosa.load(path, sr=RATE, mono=False)[0]
        return sound if sound.ndim == 2 else np.stack([sound, sound])

    song = stereo(work / "source.wav")
    voices = work / "voices.wav"
    if not voices.is_file():
        _write(voices, _on(device, "split", lambda on: split(song, models, on)), RATE)
    hers = work / "hers.wav"
    if not hers.is_file():
        sound, shift = _on(device, "sing", lambda on: sing(voices, prompt, models, source, on))
        say(shift=shift)
        _write(hers, sound, SING_RATE)
    done = mix(song, stereo(voices), stereo(hers))
    out.parent.mkdir(parents=True, exist_ok=True)
    how = {"compression_level": 0.1} if out.suffix == ".mp3" else {}
    _write(out, done, RATE, **how)
    progress("mix", 1.0)
    return {"finished": True, "seconds": round(soundfile.info(out).duration)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--studio", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--prompt", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    # The models are on disk already (setup.py): nothing here asks the network.
    os.environ["HF_HUB_OFFLINE"] = "1"
    # The card is not hidden from PyTorch for the processor's sake: on Windows its CUDA
    # build then crashes in NVIDIA's own library (SG16). `device` alone decides.
    paths = [p.resolve() for p in (args.studio, args.work, args.prompt, args.out)]
    # The singing model asks for `openai/whisper-base` by name: a folder here.
    os.chdir(paths[0] / "models")
    try:
        # What the models print is for the log, not among the JSON lines.
        with contextlib.redirect_stdout(sys.stderr):
            result = make(*paths, args.device, max(1, args.threads))
    except StudioError as e:
        say(error=str(e))
        return 2
    say(**result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
