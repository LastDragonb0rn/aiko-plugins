"""Whether a secret was left anywhere it must not be.

The value goes past the logs, the memory and the brain by design; this is the
check on the real thing. Right after the owner confirmed one, when Core has it
anyway, Core looks for it in everything it and the brain's CLI keep on the
disk, and writes to its log where it was found: file names and counts, never
the value. Nobody else can do this check, since nobody else can open a secret.
"""

from __future__ import annotations

import os
import re
import threading
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

from loguru import logger

# Sound, pictures and models: text is not kept in them, and they are large.
_NOT_TEXT = frozenset(
    ".wav .mp3 .ogg .opus .flac .m4a .png .jpg .jpeg .webp .gif .mp4 .mkv .webm .vrm .glb "
    ".onnx .safetensors .pt .pth .gguf .exe .dll .pyd .so .apk .whl".split()
)
_CHUNK = 256 * 1024
# The search is in no hurry, and a conversation is: a piece at a time, then a rest
# this many times longer. Searched in one go, it held Python for as long as it
# ran, and the voice check beside it took ten times longer.
_REST = 3.0
_MAX_BYTES = 512 * 1024 * 1024
# A short number is in some log by chance: the owner is not frightened by it.
_TELLING = 6

_running = threading.Lock()


def places() -> list[Path]:
    """Where to look; who runs the vault puts its own in place of this."""
    raise RuntimeError("nobody said where to look")


def _files(roots: Iterable[Path]) -> Iterator[Path]:
    seen: set[Path] = set()
    for root in roots:
        if root.is_file():
            inside: Iterable[Path] = [root]
        else:
            inside = (Path(folder) / name for folder, _, names in os.walk(root) for name in names)
        for path in inside:
            if path.suffix.lower() not in _NOT_TEXT and path not in seen:
                seen.add(path)
                yield path


class _Sought:
    """The value on its own, as text files, SQLite and JSON keep it."""

    def __init__(self, value: str):
        import json

        self._forms = {value.encode(), json.dumps(value)[1:-1].encode(), value.encode("utf-16-le")}
        self._alone = re.compile(
            rb"(?<![0-9A-Za-z.])(?:"
            + b"|".join(re.escape(f) for f in self._forms)
            + rb")(?![0-9A-Za-z])"
        )

    def finditer(self, text: bytes) -> Iterator[re.Match[bytes]]:
        # A plain look first: it is a hundred times faster, and mostly the answer.
        if any(form in text for form in self._forms):
            yield from self._alone.finditer(text)


def _count(path: Path, pattern: _Sought, overlap: int, rest: float) -> int:
    found, tail = 0, b""
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            began = time.perf_counter()
            text = tail + chunk
            # One that may go on in the next piece is counted with that piece.
            edge = max(0, len(text) - overlap)
            found += sum(1 for m in pattern.finditer(text) if m.start() < edge)
            tail = text[edge:]
            if rest:
                time.sleep((time.perf_counter() - began) * rest)
    return found + sum(1 for _ in pattern.finditer(tail))


def find_traces(
    value: str, roots: Iterable[Path], *, rest: float = 0.0
) -> tuple[dict[str, int], int, list[str]]:
    """Where `value` is on the disk: files with counts, how many were read, the names of the others.

    `rest` is how many times longer than it worked the search pauses after each piece.
    """
    pattern, overlap = _Sought(value), len(value) * 6 + 8
    where: dict[str, int] = {}
    read = 0
    missed: list[str] = []
    for path in _files(roots):
        try:
            if path.stat().st_size > _MAX_BYTES:
                missed.append(path.name)
                continue
            count = _count(path, pattern, overlap, rest)
        except OSError:
            missed.append(path.name)
            continue
        read += 1
        if count:
            where[str(path)] = count
    return where, read, missed


def _look(value: str) -> None:
    try:
        where, read, missed = find_traces(value, places(), rest=_REST)
        note = f"{read} files read, {len(missed)} not"
        if missed:
            # Those with keys are shut to the vault's process (`vault_place.KEYS`).
            more = ", ..." if len(missed) > 5 else ""
            note += f": {', '.join(sorted(missed)[:5])}{more}"
        if not where:
            logger.info(f"Vault: the secret just given is in none of our files ({note})")
            return
        chance = " (it is short, so this may be chance)" if len(value) < _TELLING else ""
        listed = ", ".join(f"{path} x{count}" for path, count in sorted(where.items())[:20])
        logger.warning(f"Vault: the secret just given is on the disk{chance}: {listed} ({note})")
    except Exception as e:  # noqa: BLE001 - the error may quote the value: a type only
        logger.warning(f"Vault: could not look for traces ({type(e).__name__})")
    finally:
        _running.release()


def look_for_traces(value: str) -> None:
    """Look in the background, one search at a time."""
    if _running.acquire(blocking=False):
        threading.Thread(target=_look, args=(value,), name="vault-traces", daemon=True).start()
