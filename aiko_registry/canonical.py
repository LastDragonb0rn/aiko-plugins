"""Canonical JSON and the bytes an index signature covers.

Core verifies with the same construction (`companion/pluginhost/registry.py`
in the Aiko repository); `tests/test_sign.py` pins a digest both must match.
"""

import hashlib
import json
from typing import Any

SIGNING_CONTEXT = b"aiko.registry.index/1\x00"
# The ratings file is signed by the same keys under its own context, so an
# index signature can never be passed off as a ratings one or the other way.
RATINGS_CONTEXT = b"aiko.registry.ratings/1\x00"
# The root of the list in parts (`parts.py`), for the same reason.
ROOT_CONTEXT = b"aiko.registry.root/2\x00"


def canonical(value: Any) -> bytes:
    """JSON with sorted keys, no spaces and UTF-8 text: one spelling per value."""
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def signing_payload(signed: Any, context: bytes = SIGNING_CONTEXT) -> bytes:
    """What the Ed25519 signature is made over: a context string and a digest."""
    return context + hashlib.sha256(canonical(signed)).digest()
