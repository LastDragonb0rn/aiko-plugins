"""The seal between the page and this process: what is in it, Core carries and cannot read.

The page's side of the same scheme is `seal.js`; README.md draws it. One talk:

1. the page says hello, this process answers with a session id and a one-time P-256 key;
2. the page makes a one-time key too; ECDH and HKDF-SHA256 give two AES-256-GCM
   keys, one for each direction, salted with everything said so far;
3. each message is counted and padded, and its direction and number are bound in, so
   a carrier can neither replay it, nor turn it round, nor tell a code from a value
   by its length.

This keeps a carrier that only passes messages on, writes them down or leaks its
logs. It does not stop one that swaps the two keys: README.md, "What it does not prove".
"""

import base64
import binascii
import hashlib
import json
import os
import struct
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

PROTOCOL = "aiko-vault-trial-1"
TO_VAULT, TO_PAGE = "to-vault", "to-page"
#: Every message is filled up to a multiple of this, so its length says nothing.
BLOCK = 1024


class SealError(Exception):
    """A message that was not made for this session, or was changed on the way."""


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def unb64(text: Any) -> bytes:
    try:
        return base64.b64decode(str(text), validate=True)
    except (binascii.Error, ValueError) as e:
        raise SealError("not base64") from e


def fields(*parts: str | bytes) -> bytes:
    """Each part after its length, so two different lists never give the same bytes."""
    raw = [part.encode("utf-8") if isinstance(part, str) else part for part in parts]
    return b"".join(struct.pack(">I", len(part)) + part for part in raw)


def pad(message: dict[str, Any]) -> bytes:
    text = json.dumps(message, ensure_ascii=False).encode("utf-8")
    body = struct.pack(">I", len(text)) + text
    return body + bytes(-len(body) % BLOCK)


def unpad(body: bytes) -> dict[str, Any]:
    size = struct.unpack(">I", body[:4])[0]
    message = json.loads(body[4 : 4 + size])
    if not isinstance(message, dict):
        raise SealError("not a message")
    return message


class Session:
    """One talk with one page. Its private key never leaves this process."""

    def __init__(self) -> None:
        self.id = b64(os.urandom(16))
        self._private = ec.generate_private_key(ec.SECP256R1())
        self.key = b64(
            self._private.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        )
        self._page = ""
        self._keys: dict[str, AESGCM] = {}
        self._seen = 0

    def _agree(self, page: str) -> dict[str, AESGCM]:
        try:
            peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), unb64(page))
        except ValueError as e:
            raise SealError("not a P-256 key") from e
        shared = self._private.exchange(ec.ECDH(), peer)
        salt = hashlib.sha256(fields(PROTOCOL, self.id, unb64(self.key), unb64(page))).digest()
        return {
            way: AESGCM(HKDF(SHA256(), 32, salt, fields(PROTOCOL, way)).derive(shared))
            for way in (TO_VAULT, TO_PAGE)
        }

    def open(self, request: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """A page's sealed message: its number and what it says."""
        page, number = str(request.get("key") or ""), request.get("n")
        # The first message settles the page's key and no later one changes it.
        keys = self._keys if page == self._page and self._keys else self._agree(page)
        if self._page and page != self._page:
            raise SealError("another page's key")
        if type(number) is not int or not self._seen < number < 2**32:
            raise SealError("an old message")
        try:
            body = keys[TO_VAULT].decrypt(
                unb64(request.get("iv")),
                unb64(request.get("data")),
                fields(PROTOCOL, TO_VAULT, str(number)),
            )
        except (InvalidTag, ValueError) as e:
            raise SealError("it does not open") from e
        self._page, self._keys, self._seen = page, keys, number
        return number, unpad(body)

    def seal(self, number: int, message: dict[str, Any]) -> dict[str, Any]:
        """The answer to the page's message `number`."""
        iv = os.urandom(12)
        data = self._keys[TO_PAGE].encrypt(
            iv, pad(message), fields(PROTOCOL, TO_PAGE, str(number))
        )
        return {"n": number, "iv": b64(iv), "data": b64(data)}
