# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""The interface a mood model implements.

Her mood is two numbers that move slowly: valence (pleasant/unpleasant) and
arousal (wound up/flat), plus how warm she is towards each person she knows.
What moves those numbers, and how fast they settle back, is the swappable part.
Everything around it stays the core's (`companion.emotion.engine`): keeping the
state across restarts, telling the avatar, putting one line about it in front
of the model, and showing it in the hub.

So a model only does arithmetic on events. The built-in one
(`companion.emotion.model.AppraisalMood`) adds a fixed nudge per event and
decays exponentially; a plugin could run a sentiment model on what people say,
or a whole OCC appraisal, and the rest of the app would not notice.

A plugin registers one with `ctx.add_mood_model("name", factory)`, and the user
picks it with the `mood_backend` setting. The factory is called once per
process with the persona's `MoodProfile`.

All times are wall-clock seconds (`time.time()`), not monotonic ones: the state
is saved, and a mood restored the next morning has to know a night went by.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

# Defined beside the mood tracker and only named here: the event stream
# (`CompanionEvent.affect`) uses the same type, and the SDK already depends on
# the event stream.
from .events import Affect as Nudge

# What a `MoodEvent.kind` can be.
HER_EMOTION = "her_emotion"
USER_TURN = "user_turn"
EVENT = "event"


@dataclass(frozen=True)
class Appraisal:
    """One kind of thing people say to her, and what it does to her.

    Parameters:
        name: What the rule is called in logs: `praise`, `insult`, ...
        nudge: What it does to her mood, per matching turn.
        keywords: Word stems that mark it. Language-specific, so they come
            from the persona file; a match is any word starting with one.
    """

    name: str
    nudge: Nudge
    keywords: tuple[str, ...] = ()


@dataclass(frozen=True)
class MoodProfile:
    """Her temperament, as the persona describes it.

    Parameters:
        baseline_valence: Where valence settles when nothing happens.
        baseline_arousal: Where arousal settles.
        half_life_s: How long it takes to close half the distance back.
        arousal_half_life_s: The same for arousal alone; 0 means
            `half_life_s`. Being wound up usually passes sooner than being
            pleased or sour.
        emotions: What each of her own emotion tags does to her mood, at full
            intensity, before `emotion_weight`.
        emotion_weight: How much one tagged reply counts: small, so a mood
            builds over several replies instead of flipping on one.
        appraisals: Rules for reading what people say to her.
        events: What outside events do, by `"<origin>.<kind>"` (or just the
            origin), for events that carry no nudge of their own.
        affinity_rate: How much one turn's appraisal moves her feeling about
            whoever said it.
        affinity_half_life_days: How slowly a feeling about someone fades
            when they are not around.
    """

    baseline_valence: float = 0.0
    baseline_arousal: float = 0.5
    half_life_s: float = 600.0
    arousal_half_life_s: float = 0.0
    emotions: dict[str, Nudge] = field(default_factory=dict)
    emotion_weight: float = 0.1
    appraisals: tuple[Appraisal, ...] = ()
    events: dict[str, Nudge] = field(default_factory=dict)
    affinity_rate: float = 0.25
    affinity_half_life_days: float = 30.0


@dataclass(frozen=True)
class MoodEvent:
    """Something that may move her mood.

    Parameters:
        kind: `her_emotion` (she tagged a reply), `user_turn` (somebody said
            something to her) or `event` (something outside the
            conversation).
        subject: Who it concerns: the memory subject of the person talking
            (`speaker:3`, `user`), or None when nobody in particular.
        emotion: For `her_emotion`, the persona's tag name.
        intensity: For `her_emotion`, 0..1.
        text: For `user_turn`, what was said, without a speaker mark.
        origin: For `event`, where it came from (`idle`, `game.x`, ...).
        name: For `event`, what kind of event it is within that origin.
        nudge: For `event`, how far the source itself says it moves her.
            None leaves it to the model (and the persona's `events` map).
    """

    kind: str
    subject: str | None = None
    emotion: str | None = None
    intensity: float = 1.0
    text: str | None = None
    origin: str | None = None
    name: str | None = None
    nudge: Nudge | None = None


@dataclass(frozen=True)
class MoodState:
    """Where her mood is right now.

    Parameters:
        valence: -1 (miserable) .. 1 (delighted).
        arousal: 0 (flat) .. 1 (wound up).
    """

    valence: float
    arousal: float


class MoodModel(ABC):
    """Events in, a mood and per-person affinity out.

    Called on the event loop, so keep each call cheap: anything slow (a
    sentiment model) belongs in a thread the model manages itself, with
    `observe` only queueing work.
    """

    @abstractmethod
    def observe(self, event: MoodEvent, now: float) -> None:
        """Let something move the mood.

        Args:
            event: What happened.
            now: Wall-clock time it happened at.
        """

    @abstractmethod
    def state(self, now: float) -> MoodState:
        """The mood at `now`, decayed for however long has passed."""

    @abstractmethod
    def affinity(self, subject: str, now: float) -> float:
        """How she feels about one person: -1 (can't stand them) .. 1 (adores them).

        Somebody she has never met is 0.
        """

    @abstractmethod
    def affinities(self, now: float) -> dict[str, float]:
        """Everyone she has a feeling about, by subject."""

    @abstractmethod
    def snapshot(self) -> dict[str, Any]:
        """Everything needed to pick up where she left off, as plain JSON data."""

    @abstractmethod
    def restore(self, data: dict[str, Any], now: float) -> None:
        """Pick up from a `snapshot()`. An empty dict means starting fresh.

        Args:
            data: What `snapshot()` returned, possibly from an older version
                of the model: ignore what is not understood.
            now: Wall-clock time of the restore.
        """

    def reset_mood(self, now: float) -> None:
        """Put the mood back at the baseline, keeping how she feels about people."""
        data = self.snapshot()
        data.pop("mood", None)
        self.restore(data, now)

    def forget_person(self, subject: str, now: float) -> None:
        """Drop her feeling about one person."""

    def refile(self, old_subject: str, new_subject: str, now: float) -> None:
        """Two subjects turned out to be one person: fold `old_subject` into the other."""
