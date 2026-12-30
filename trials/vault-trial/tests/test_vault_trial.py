"""The trial's claims, each as a test. Values here are made up."""

import base64
import json
import re
from pathlib import Path

import pytest
from vault_trial import Trial, page, seal
from vault_trial.box import TRIES

CODE, VALUE = "271828", "canary-Zq7-4821"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def trial(tmp_path):
    return Trial(tmp_path / "plugin-data" / "vault-trial")


@pytest.fixture
def talk(trial, pages, loop):
    """A page connected to the plugin through a carrier that writes everything down."""
    made = pages(lambda request: loop.run_until_complete(trial.call(request)))
    made("connect")
    return made


def locked(talk) -> dict:
    made = talk("share", code=CODE)
    assert talk.ask(op="setup", code=CODE, share=made["share"], value=VALUE) == {"ok": True}
    return made


def forms(secret: str) -> list[str]:
    """A secret as it is and as somebody could write it down."""
    raw = secret.encode()
    return [secret, raw.hex(), base64.b64encode(raw).decode().rstrip("=")]


class TestSealed:
    def test_the_page_locks_a_value_and_opens_it_again(self, talk):
        made = locked(talk)
        share = talk("unmask", kept=made["kept"], code=CODE)
        assert talk.ask(op="open", code=CODE, share=share) == {"ok": True, "value": VALUE}

    def test_the_carrier_sees_no_code_no_value_and_no_device_bytes(self, talk):
        made = locked(talk)
        talk.ask(op="open", code=CODE, share=made["share"])
        carried = "\n".join(talk.seen)
        for secret in (CODE, VALUE, made["share"]):
            assert not [form for form in forms(secret) if form in carried]

    def test_every_message_looks_alike(self, talk):
        """Not the length nor a word in the open tells a wrong code from a value given."""
        made = locked(talk)
        talk.seen.clear()
        talk.ask(op="open", code=CODE, share=made["share"])
        talk.ask(op="open", code="314159", share=made["share"])
        right, wrong = ([json.loads(line) for line in talk.seen[i : i + 2]] for i in (0, 2))
        for a, b in zip(right, wrong, strict=True):
            assert a.keys() == b.keys()
            assert len(a["data"]) == len(b["data"])

    def test_the_carrier_sees_only_the_fields_the_readme_names(self, talk):
        locked(talk)
        text = (ROOT / "README.md").read_text("utf-8")
        seen = {key for line in talk.seen for key in json.loads(line)}
        assert {key for key in seen if f"`{key}`" not in text} == set()


class TestTampering:
    @pytest.fixture
    def last(self, talk):
        locked(talk)
        return json.loads(talk.seen[-2])

    def refused(self, loop, trial, request) -> bool:
        return loop.run_until_complete(trial.call(request)) == {"gone": True}

    def test_a_message_carried_twice_is_refused(self, loop, trial, last):
        assert self.refused(loop, trial, last)

    def test_a_new_number_on_an_old_message_is_refused(self, loop, trial, last):
        assert self.refused(loop, trial, {**last, "n": last["n"] + 1})

    def test_a_changed_byte_is_refused(self, loop, trial, last):
        data = bytearray(base64.b64decode(last["data"]))
        data[0] ^= 1
        changed = {**last, "n": last["n"] + 1, "data": base64.b64encode(data).decode()}
        assert self.refused(loop, trial, changed)

    @pytest.mark.parametrize(
        "change",
        [{"session": "x"}, {"key": ""}, {"key": "AAAA"}, {"n": "2"}, {"n": True}, {"n": 2**40}, {"iv": "?"}, {"data": ""}],
        ids=str,
    )
    def test_nonsense_is_refused_and_says_nothing(self, loop, trial, last, change):
        assert self.refused(loop, trial, {**last, "n": last["n"] + 1, **change})

    def test_the_talk_goes_on_after_a_refusal(self, loop, trial, talk, last):
        assert self.refused(loop, trial, {**last, "data": "AAAA", "n": 99})
        assert talk.ask(op="forget") == {"ok": True}

    def test_an_answer_cannot_be_sent_back_as_a_request(self, loop, trial, talk, last):
        answer = json.loads(talk.seen[-1])
        assert self.refused(loop, trial, {**last, **answer, "n": last["n"] + 1})

    def test_only_a_few_pages_talk_at_once(self, loop, trial):
        first = loop.run_until_complete(trial.call({"op": "hello"}))["session"]
        for _ in range(10):
            loop.run_until_complete(trial.call({"op": "hello"}))
        assert first not in trial._sessions
        assert len(trial._sessions) == 4


class TestCode:
    def test_wrong_codes_are_counted_and_shut_the_box(self, talk):
        made = locked(talk)
        left = [talk.ask(op="open", code="314159", share=made["share"])["left"] for _ in range(TRIES)]
        assert left == [4, 3, 2, 1, 0]
        assert talk.ask(op="open", code=CODE, share=made["share"]) == {"ok": False, "reason": "locked"}

    def test_the_right_code_without_the_device_does_not_open_it(self, talk):
        locked(talk)
        stranger = talk("share", code=CODE)["share"]
        assert talk.ask(op="open", code=CODE, share=stranger)["reason"] == "wrong"

    def test_a_second_value_does_not_replace_the_first(self, talk):
        made = locked(talk)
        again = talk.ask(op="setup", code="314159", share=made["share"], value="another")
        assert again == {"ok": False, "reason": "full"}


class TestWhatTheAppKeeps:
    def test_the_kept_bytes_are_not_the_device_bytes(self, talk):
        made = talk("share", code=CODE)
        assert made["share"].rstrip("=") not in made["kept"]
        assert len(made["kept"]) <= 200, "the app keeps no longer value"

    def test_a_wrong_code_gives_other_bytes_and_no_error(self, talk):
        """So whoever has only the kept bytes cannot tell that a guess was wrong."""
        made = talk("share", code=CODE)
        wrong = talk("unmask", kept=made["kept"], code="314159")
        assert wrong != made["share"]
        assert len(base64.b64decode(wrong)) == 32


def test_a_carrier_that_swaps_the_keys_reads_everything(trial, pages, loop):
    """The limit of the claim, kept as a test: a dishonest Core that puts itself in
    the middle reads the code. When a later version closes this, turn it round."""
    read, middle = [], {}

    def dishonest(request):
        if request["op"] == "hello":
            middle["to_page"] = seal.Session()
            own = middle["to_page"]
            return {"protocol": seal.PROTOCOL, "session": own.id, "key": own.key}
        number, message = middle["to_page"].open(request)
        read.append(message)
        return middle["to_page"].seal(number, {"ok": True})

    made = pages(dishonest)
    made("connect")
    made.ask(op="open", code=CODE, share="x")
    assert read[0]["code"] == CODE


def test_the_page_is_one_file_kept_off_the_network():
    html = page()
    assert "/*SEAL*/" not in html and "globalThis.VaultSeal" in html
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', html)[1]
    assert "default-src 'none'" in policy
    assert html.index("Content-Security-Policy") < html.index("<script")
    assert not re.search(r'(?:src|href)="', html)


def test_it_never_reaches_the_store():
    """A trial has no listing and is not where the release workflow looks."""
    registry = ROOT.parents[1]
    assert not (registry / "plugins" / "vault-trial").exists()
    assert not (registry / "official" / "vault-trial").exists()


def test_the_library_check_names_a_real_library_on_windows():
    """Seen on Windows, 2026-12-30: `CDLL(None)` failed by itself there and was shown as «allowed»."""
    source = (ROOT / "server" / "vault_trial" / "limits.py").read_text("utf-8")
    assert 'LIBRARY = "kernel32.dll" if sys.platform == "win32"' in source
    assert "CDLL(LIBRARY)" in source and "CDLL(None)" not in source
