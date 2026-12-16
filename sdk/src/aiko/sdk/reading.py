# Generated from LastDragonb0rn/aisuka server/aiko by scripts/export_sdk.py. Do not edit.
"""Reading a long text aloud in her voice, from a plugin's tool (SDK 1.11).

A tool answers with one of these, and Core does the reading: a few
sentences at a time between her replies, stopping when someone talks and
keeping its place per `key`. The text itself never reaches her context,
only a note that reading has started. Works the same in the sandbox::

    async def read_chapter(params, chapter: int):
        await params.result_callback(read_aloud(text, key=f"books:{book}", start=place))
"""

import json
import os
from pathlib import Path
from typing import Any

#: The marker keys, as Core's reader (`companion.core.reading`) looks for them.
READ = "read_aloud"
CONTINUE = "read_aloud_continue"
STOP = "read_aloud_stop"


def read_aloud(text: str, *, key: str, start: int = 0, title: str = "", **extra: Any) -> dict:
    """A tool result that makes her read `text` aloud from character `start`.

    Args:
        text: Up to about 200,000 characters; the rest is not read.
        key: Names the text, e.g. "books:war-and-peace:ch3": where reading
            stopped is kept under it.
        start: The character to start from (a saved bookmark).
        title: What she calls it ("chapter three").
        extra: Anything else for her to read in the result (not the text).
    """
    return {**extra, READ: {"text": text, "key": key, "start": int(start), "title": title}}


def continue_reading(**extra: Any) -> dict:
    """A tool result that goes on reading where it paused."""
    return {**extra, CONTINUE: True}


def stop_reading(**extra: Any) -> dict:
    """A tool result that stops reading and keeps the place."""
    return {**extra, STOP: True}


def place(key: str) -> int:
    """Where reading `key` stopped, as a character offset (0 when never read).

    Core keeps every place in `~/.aiko/reading.json`; a plugin reads it here
    to start again from it, or to tell what was already heard (no spoilers).
    """
    try:
        from companion.prefs import aiko_home

        home = Path(aiko_home())
    except ImportError:
        # In a sandbox or the SDK on its own: the same place Core uses.
        home = Path(os.environ.get("AIKO_HOME") or Path.home() / ".aiko")
    try:
        data = json.loads((home / "reading.json").read_text(encoding="utf-8"))
        return int((data.get(key) or {}).get("position", 0))
    except (OSError, ValueError, AttributeError, TypeError):
        return 0
