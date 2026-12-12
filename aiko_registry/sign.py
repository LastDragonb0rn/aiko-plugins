"""Signing the index, and checking a signed one.

A signed index is an envelope:

    {"signatures": [{"keyid": "...", "sig": "<base64>"}], "signed": {...}}

Only `signed` is covered. The private key lives in the registry's
`AIKO_REGISTRY_SIGNING_KEY` Actions secret and nowhere else; the public keys
are in `keys/index-keys.json` here and compiled into Core.
"""

import base64
import json
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)

from .canonical import SIGNING_CONTEXT, signing_payload


class SignatureError(ValueError):
    """An index whose signature is missing, unknown or wrong."""


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def generate() -> tuple[str, str]:
    """A new key pair as (private, public), both base64 of the raw bytes."""
    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())
    public = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return _b64(private), _b64(public)


def public_of(private_b64: str) -> str:
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64))
    return _b64(key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))


def sign(
    signed: dict[str, Any], *, keyid: str, private_b64: str, context: bytes = SIGNING_CONTEXT
) -> dict[str, Any]:
    """The envelope for `signed`, signed by one key."""
    key = Ed25519PrivateKey.from_private_bytes(base64.b64decode(private_b64.strip()))
    sig = key.sign(signing_payload(signed, context))
    return {"signatures": [{"keyid": keyid, "sig": _b64(sig)}], "signed": signed}


def load_keys(path: Path) -> dict[str, str]:
    """keyid -> public key (base64) from `keys/index-keys.json`."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {k["keyid"]: k["public_key"] for k in data["keys"]}


def verify(
    envelope: Any, keys: dict[str, str], context: bytes = SIGNING_CONTEXT
) -> dict[str, Any]:
    """The `signed` part, when at least one signature by a known key holds."""
    if not isinstance(envelope, dict) or not isinstance(envelope.get("signed"), dict):
        raise SignatureError("not a signed index")
    payload = signing_payload(envelope["signed"], context)
    for entry in envelope.get("signatures") or []:
        public = keys.get(str(entry.get("keyid")))
        if not public:
            continue
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(public)).verify(
                base64.b64decode(entry["sig"]), payload
            )
        except (InvalidSignature, ValueError, KeyError, TypeError):
            continue
        return envelope["signed"]
    raise SignatureError("no valid signature by a registry key")
