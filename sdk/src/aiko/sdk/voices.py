# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""The interface a voice-recognition backend implements.

Telling people apart by voice is two halves: turning a stretch of speech into
a vector, and deciding whose vector it is. The second half belongs to the
core (`companion.identity`): it keeps the directory of known voices, enrols
new ones, and files memory by person. Only the first half is swappable, and
that is what this class is.

A backend can run the model in-process, call a server, or do something else
entirely; the core only ever sees vectors. Vectors from two different models
are not comparable, so each backend names the model its vectors come from, and
voices stored under one model are simply not matched against another's.

A plugin registers one with `ctx.add_voiceprint_backend("name", factory)`, and
the user picks it with the `identity_backend` setting.
"""

from abc import ABC, abstractmethod

import numpy as np


class VoiceprintBackend(ABC):
    """Raw speech in, a unit-length speaker vector out."""

    #: What the vectors are made with. Voices are stored under this key, so
    #: two backends that run the same model share the voices they know.
    model: str = ""

    @abstractmethod
    def embed(self, audio: bytes, sample_rate: int, num_channels: int = 1) -> np.ndarray | None:
        """Fingerprint one turn of speech.

        Called from a worker thread, never on the event loop, so it may block.
        It is only called with turns long enough to be worth fingerprinting.

        Args:
            audio: Raw signed 16-bit PCM, as the transport produces it.
            sample_rate: Its sample rate.
            num_channels: 1 or 2.

        Returns:
            A unit-length float32 vector, or None when nothing usable came
            out (the model is unavailable, the server did not answer). None
            leaves whoever spoke last as the speaker.
        """
