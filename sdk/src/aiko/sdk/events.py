# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Events a plugin can put on her event stream, and how they move her mood.

These are the types the core uses too (`companion.events` and
`companion.emotion.mood` import them from here), so a plugin's events and the
core's are the same objects. Kept free of the core's own modules so the SDK
can be installed on its own (`aiko-sdk`).
"""

import time
from dataclasses import dataclass, field
from enum import IntEnum

from pipecat.bus.messages import BusDataMessage


@dataclass(frozen=True)
class Affect:
    """How much an event moves the mood.

    The SDK exports it as `aiko.sdk.Nudge`; the core's mood engine uses
    the same type.

    Parameters:
        valence: Added to valence, before clamping.
        arousal: Added to arousal, before clamping.
    """

    valence: float = 0.0
    arousal: float = 0.0


class Priority(IntEnum):
    """How much attention an event deserves.

    `CRITICAL` is the only level the Director lets through while someone is
    still speaking.
    """

    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass(kw_only=True)
class CompanionEvent(BusDataMessage):
    """Something happened outside the conversation.

    Parameters:
        origin: The logical source: "idle", "screen", "discord.text", "game".
            Not called `source` because `BusMessage` already uses that field
            for the name of the worker that sent the message.
        kind: The kind of event within that source: "boredom", "scene_change".
        text: Ready-made text for the LLM — an event arrives already translated
            into human language, so the Director formats nothing.
        priority: How important the event is.
        ttl_s: How many seconds until the event goes stale. A stale event is
            not spoken: commenting on something that happened a minute ago is
            worse than staying quiet.
        requires_reply: False puts the event in the context silently, without
            triggering a reply.
        meta: Anything else the source needs and may want later.
        affect: How this event moves her mood, if it does. Praise lifts
            valence, losing a game does the opposite.
        say: A line to say out loud exactly as written, instead of asking the
            model for a reply; it goes into the context as hers. For a
            source that already had the model decide what to say (her
            reaction to Discord chat). The event's `text` goes into the
            context first, silently, so the line has something to be about.
        paced: The source already decides how often it speaks up (stream
            chat picks one message every so many seconds), so the
            Director's per-source debounce and per-minute budget do not
            apply. It still waits for a pause like everything else.
    """

    origin: str
    kind: str
    text: str
    priority: Priority = Priority.NORMAL
    ttl_s: float | None = None
    requires_reply: bool = True
    meta: dict = field(default_factory=dict)
    affect: Affect | None = None
    paced: bool = False
    say: str = ""
    created_at: float = field(default_factory=time.monotonic)

    @property
    def expired(self) -> bool:
        """Whether the event has outlived its `ttl_s`."""
        if self.ttl_s is None:
            return False
        return (time.monotonic() - self.created_at) > self.ttl_s

    def __str__(self):
        return f"{self.name}({self.origin}/{self.kind}, priority={self.priority.name})"
