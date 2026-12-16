# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Who is speaking to a tool, so a game can tell players apart (SDK 1.10)."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Speaker:
    """The person whose words led to this tool call.

    `key` stays the same for one person across turns and is what a game keys
    scores by. `name` is what to call them, or "" when she has not learned it.
    `sure` is False when the voice could not be told apart this turn: then
    `key` is only whoever spoke before, and a game should ask who it was.
    """

    key: str
    name: str
    sure: bool


def speaker(params: Any) -> Speaker | None:
    """Who she is talking with in this tool call, or None when nobody is known.

    In the app on one device that is its owner; in a Discord voice channel
    it is told by voice or by account.

    Args:
        params: The tool call's `params`.
    """
    given = getattr(params, "speaker", None)
    if isinstance(given, Speaker):
        return given
    if isinstance(given, dict):
        # A sandboxed plugin: Core sent who it was with the call.
        return Speaker(
            str(given.get("key", "")), str(given.get("name", "")), bool(given.get("sure"))
        )
    return from_resources(getattr(params, "app_resources", None))


def from_resources(resources: Any) -> Speaker | None:
    """Core's side: the speaker as the conversation's identity listener knows them."""
    listener = getattr(resources, "identity", None)
    current = getattr(listener, "current", None) if listener is not None else None
    if current is None:
        return None
    return Speaker(
        f"speaker:{current.id}", current.name or "", bool(getattr(listener, "sure", False))
    )
