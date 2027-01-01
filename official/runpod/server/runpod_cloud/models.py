"""What the rented computer can run, and the ready sets made of it.

Which models exist, what they are called and which languages they know is
Aiko's own catalogue (`ctx.speech.models`): this file only says which of them
the open server (`pod/server.py`) can run, by the same ids, and what each needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

PARTS = ("hearing", "voice")

# Model id: the file of pinned packages it needs (`pod/<name>.txt`).
RUNS = {
    "gigaam_v4": "gigaam",
    "gigaam_ml": "gigaam",
    "whisper_turbo": "whisper",
    "whisper_v3": "whisper",
    "teratts": "teratts",
    "espeech": "espeech",
}
# The server speaks Russian in these, whatever else the model may know.
ONLY = {"teratts": ("ru",), "espeech": ("ru",)}
# It speaks only in a voice cloned from clips, so the character must have one.
CLONES = ("espeech",)

# Cards to try, best first; the first one Runpod has is the set's price.
MODEST = (
    "NVIDIA RTX A4000",
    "NVIDIA RTX A4500",
    "NVIDIA RTX 2000 Ada Generation",
    "NVIDIA RTX A5000",
)
STRONG = (
    "NVIDIA RTX A5000",
    "NVIDIA RTX A4500",
    "NVIDIA GeForce RTX 3090",
    "NVIDIA GeForce RTX 4090",
)
SMALLEST_GB = 12
DEAREST = 1.0


@dataclass(frozen=True)
class Set:
    id: str
    hearing: tuple[str, ...]
    voice: tuple[str, ...]
    cards: tuple[str, ...]


SETS = (
    Set("quick", ("gigaam_ml", "gigaam_v4"), ("teratts",), MODEST),
    Set("lively", ("gigaam_ml", "gigaam_v4"), ("espeech",), STRONG),
    Set("any", ("whisper_v3", "whisper_turbo"), (), MODEST),
)


def offered(
    catalogue: list[dict[str, Any]], wanted: dict[str, Any]
) -> dict[str, list[dict[str, str]]]:
    """The models to choose from: known to the server, and to the language spoken now."""
    language = wanted.get("language") or "ru"
    found: dict[str, list[dict[str, str]]] = {part: [] for part in PARTS}
    for model in catalogue:
        name = model["id"]
        if name not in RUNS or language not in ONLY.get(name, (language,)):
            continue
        if name in CLONES and not wanted.get("cloned"):
            continue
        found[model["part"]].append({"id": name, "name": model["name"]})
    return found


def sets(
    models: dict[str, list[dict[str, str]]], types: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """The ready sets whose every part knows the language, each with its card and price."""
    known = {part: {m["id"] for m in models[part]} for part in PARTS}
    found = []
    for ready in SETS:
        hearing = next((m for m in ready.hearing if m in known["hearing"]), "")
        voice = next((m for m in ready.voice if m in known["voice"]), "")
        if not hearing or (ready.voice and not voice):
            continue
        card = card_of(ready.cards, types)
        found.append(
            {
                "id": ready.id,
                "hearing": hearing,
                "voice": voice,
                "gpu": card["id"] if card else "",
                "price": card["price"] if card else None,
            }
        )
    return found


def card_of(cards: tuple[str, ...], types: list[dict[str, Any]]) -> dict[str, Any] | None:
    have = {t["id"]: t for t in types}
    return next((have[c] for c in cards if c in have), None)


def cards(types: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Cards worth choosing from: NVIDIA, enough memory for any pair, not dear."""
    return [
        t
        for t in types
        if t["id"].startswith("NVIDIA") and t["gb"] >= SMALLEST_GB and t["price"] <= DEAREST
    ]


def instead(gpu: str, types: list[dict[str, Any]]) -> list[str]:
    """`gpu`, then other cards that cost no more than it: the price was agreed to."""
    price = next((t["price"] for t in types if t["id"] == gpu), 0.0)
    others = [
        c
        for c in dict.fromkeys(MODEST + STRONG)
        if c != gpu and any(t["id"] == c and t["price"] <= price for t in types)
    ]
    return [gpu, *others]


def packages(hearing: str, voice: str) -> list[str]:
    """The pinned lists this pair needs."""
    return sorted({RUNS[m] for m in (hearing, voice) if m})
