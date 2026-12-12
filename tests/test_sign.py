import hashlib

import pytest

from aiko_registry.canonical import canonical, signing_payload
from aiko_registry.sign import SignatureError, generate, sign, verify


def test_canonical_json_is_one_spelling():
    assert canonical({"b": 1, "a": ["ü", 2]}) == '{"a":["ü",2],"b":1}'.encode()


def test_signing_payload_is_pinned():
    # Core checks the same digest (tests/test_plugin_registry.py in Aiko), so a
    # change on either side shows up as a failing test, not as a refused index.
    payload = signing_payload({"schema": "aiko.registry.index/1", "serial": 1, "plugins": []})
    assert payload.startswith(b"aiko.registry.index/1\x00")
    assert hashlib.sha256(payload).hexdigest() == (
        "deba427446efaa6551e9f5d408ac01bdeadd5ca3f973c430a0a2cc6939f22180"
    )


def test_signed_index_verifies_and_tampering_is_refused():
    private, public = generate()
    envelope = sign({"serial": 3, "plugins": []}, keyid="k1", private_b64=private)
    assert verify(envelope, {"k1": public}) == {"serial": 3, "plugins": []}
    envelope["signed"]["serial"] = 4
    with pytest.raises(SignatureError):
        verify(envelope, {"k1": public})


def test_unknown_key_and_unsigned_are_refused():
    private, _ = generate()
    _, other = generate()
    envelope = sign({"serial": 1}, keyid="k1", private_b64=private)
    with pytest.raises(SignatureError):
        verify(envelope, {"k1": other})
    with pytest.raises(SignatureError):
        verify({"signatures": [], "signed": {"serial": 1}}, {"k1": other})
