"""The song file a person gives: its tags, its length, and its sound for the studio."""

from __future__ import annotations

import re
import wave
from pathlib import Path

RATE = 44100
MIN_S = 20
MAX_S = 8 * 60
SUFFIXES = (".mp3", ".m4a", ".flac", ".wav", ".ogg", ".opus")


class BadSong(ValueError):
    """The file cannot be learned; the message is a code the page has words for."""


def _tag(tags: dict[str, str], name: str) -> str:
    value = next((v for k, v in tags.items() if k.lower() == name), "")
    return " ".join(str(value).split())[:200]


def _from_name(name: str) -> tuple[str, str]:
    """`01 - Iri - Olhos_Vermelhos.mp3` → ("Olhos Vermelhos", "Iri")."""
    stem = " ".join(Path(name).stem.replace("_", " ").split())
    stem = re.sub(r"^\d{1,3}\s*[.-]?\s+(?=\S)", "", stem)
    artist, dash, title = stem.partition(" - ")
    return (title.strip(), artist.strip()) if dash and title.strip() else (stem, "")


def look(path: Path, name: str) -> dict[str, object]:
    """What the song is called, whose it is, and how long it lasts."""
    import av

    if path.suffix.lower() not in SUFFIXES:
        raise BadSong("bad_file")
    try:
        with av.open(str(path)) as file:
            if not file.streams.audio:
                raise BadSong("bad_file")
            stream = file.streams.audio[0]
            tags = {**dict(stream.metadata), **dict(file.metadata)}
            if file.duration:
                seconds = file.duration / av.time_base
            else:
                seconds = float((stream.duration or 0) * (stream.time_base or 0))
    except (av.FFmpegError, OSError) as e:
        raise BadSong("bad_file") from e
    if seconds > MAX_S:
        raise BadSong("too_long")
    if 0 < seconds < MIN_S:
        raise BadSong("too_short")
    title, artist = _from_name(name)
    return {
        "title": _tag(tags, "title") or title,
        "artist": _tag(tags, "artist") or artist,
        "seconds": round(seconds),
    }


def decode(path: Path, to: Path) -> int:
    """The sound as 44.1 kHz stereo wav, whole or not at all; its seconds."""
    import av

    part, frames = to.with_name(f"{to.name}.part"), 0
    try:
        with av.open(str(path)) as file, wave.open(str(part), "wb") as out:
            out.setnchannels(2)
            out.setsampwidth(2)
            out.setframerate(RATE)
            resampler = av.AudioResampler(format="s16", layout="stereo", rate=RATE)

            def write(frame) -> int:
                written = 0
                for ready in resampler.resample(frame):
                    out.writeframes(ready.to_ndarray().tobytes())
                    written += ready.samples
                return written

            for frame in file.decode(audio=0):
                frames += write(frame)
                if frames > MAX_S * RATE:
                    raise BadSong("too_long")
            frames += write(None)
    except (av.FFmpegError, OSError) as e:
        part.unlink(missing_ok=True)
        raise BadSong("bad_file") from e
    except BadSong:
        part.unlink(missing_ok=True)
        raise
    if frames < MIN_S * RATE:
        part.unlink(missing_ok=True)
        raise BadSong("too_short")
    part.replace(to)
    return round(frames / RATE)
