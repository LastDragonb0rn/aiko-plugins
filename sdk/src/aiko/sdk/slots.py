# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Named places in the voice pipeline where a plugin's processors go."""

from enum import StrEnum


class Slot(StrEnum):
    """Where in the pipeline a stage is inserted.

    The skeleton itself (transport, STT, the context aggregators, LLM, TTS) is
    owned by the core: putting the aggregators in the wrong order is the most
    common silent bug in a Pipecat app, so plugins get slots between the fixed
    parts rather than the list itself.

    In pipeline order:
    """

    # Raw audio from the transport, before speech recognition.
    AFTER_INPUT = "after_input"
    # Transcriptions, before the user turn is aggregated into the context.
    AFTER_STT = "after_stt"
    # The aggregated context, right before the LLM runs.
    BEFORE_LLM = "before_llm"
    # The LLM's text, before the core's own text processing (emotion tags).
    AFTER_LLM = "after_llm"
    # The text that is about to be spoken.
    BEFORE_TTS = "before_tts"
    # Everything that has been played, before the assistant turn is recorded.
    AFTER_OUTPUT = "after_output"
