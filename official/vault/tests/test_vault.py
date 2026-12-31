"""What the README promises, tried on the vault itself, with made-up secrets."""

import json
import re
import time

import pytest
from vault_page_client import PHONE, TABLET, Refused

VALUE, CODE, WRONG = "canary-Zq7-4821", "271828", "902746"


@pytest.fixture
def tablet(aiko):
    """A device with the vault open: a code is set, one secret is in."""
    page = aiko.page(TABLET)
    page.set_up(CODE)
    page.ask("add", name="door code", value=VALUE)
    return page


def begin(aiko, device=TABLET, **more):
    """The owner asked Aiko for the secret in a conversation on `device`."""
    found = aiko.core("find", name="door code")["ok"]
    return aiko.core("begin", device=device, secret_id=found["id"], **more)["ok"]


def refused(what, *args, **kwargs):
    with pytest.raises(Refused) as caught:
        what(*args, **kwargs)
    return caught.value


def test_the_owner_gets_the_secret_and_whoever_carries_the_messages_does_not(aiko, tablet):
    asked = begin(aiko)
    assert tablet.give(CODE) == VALUE
    ended = aiko.core("wait", id=asked["id"])["ok"]
    assert (ended["outcome"], ended["value"]) == ("confirmed", "")
    everything = "".join(aiko.passed)
    assert "sealed" in everything or "session" in everything  # it did look at the messages
    assert VALUE not in everything and CODE not in everything


def test_nothing_that_is_kept_shows_the_secret_or_the_code(aiko, tablet):
    begin(aiko)
    tablet.give(CODE)
    kept = json.dumps([[*names, value] for names, value in aiko.store.kept.items()])
    files = "".join(f.read_text("utf-8") for f in aiko.home.rglob("*") if f.is_file())
    assert aiko.store.kept and "door code" in files
    for secret in (VALUE, CODE):
        assert secret not in kept + files + tablet.kept


def test_the_value_leaves_for_the_voice_once_and_only_if_it_was_asked_for_aloud(aiko, tablet):
    asked = begin(aiko, delivery="aloud")
    tablet.give(CODE)
    assert aiko.core("wait", id=asked["id"])["ok"]["value"] == VALUE
    assert aiko.core("wait", id=asked["id"])["ok"]["value"] == ""


def test_core_can_ask_for_no_value_and_change_nothing(aiko, tablet):
    from aiko_vault.pages import OPERATIONS as of_the_page

    for op in sorted(of_the_page - {"cancel"}):
        assert "no such request" in aiko.core(op).get("error", ""), op
    assert VALUE not in json.dumps([aiko.core("names"), aiko.core("find", name="door code")])


def test_five_wrong_codes_lock_it_and_a_restart_does_not_help(aiko, tablet):
    begin(aiko)
    for left in (4, 3, 2, 1):
        found = refused(tablet.give, WRONG)
        assert (found.reason, found.answer["left"]) == ("wrong", left)
    aiko.start()
    tablet.connect()
    begin(aiko)
    found = refused(tablet.give, WRONG)
    assert found.reason == "locked" and 0 < found.answer["seconds"] <= 60
    assert refused(tablet.give, CODE).reason == "locked"  # the right one waits as well


def test_the_right_code_on_a_device_nobody_let_in_opens_nothing(aiko, tablet):
    phone = aiko.page(PHONE)
    begin(aiko, PHONE)
    phone.fresh = phone._do("share")
    assert refused(phone.give, CODE).reason != ""
    phone.fresh = ""

    phone.ask_in()
    tablet.prove("admit", CODE, which=tablet.state()["asking"]["id"])
    begin(aiko, PHONE)
    assert phone.give(CODE) == VALUE
    assert aiko.core("forget_device", device=PHONE)["ok"] is True
    begin(aiko, PHONE)
    refused(phone.give, CODE)


def test_a_secret_asked_for_on_one_device_is_given_on_no_other(aiko, tablet):
    asked = begin(aiko)
    phone = aiko.page(PHONE)
    phone.kept = tablet.kept  # even with a copy of all that the tablet keeps
    share = tablet._do("unmask", kept=tablet.own_kept(), code=CODE)
    assert refused(phone.ask, "give", id=asked["id"], code=CODE, share=share).reason == "gone"
    assert tablet.give(CODE) == VALUE


def test_after_the_code_is_changed_the_old_one_opens_nothing(aiko, tablet):
    tablet.prove("code", CODE, new_code=WRONG)
    begin(aiko)
    refused(tablet.give, CODE)
    begin(aiko)
    assert tablet.give(WRONG) == VALUE


def test_a_page_on_an_unprotected_way_gets_no_talk(aiko):
    sender = {"device": TABLET, "secure": False}
    assert aiko.run(aiko.call({"op": "hello", "from": sender})) == {"insecure": True}


def test_a_new_version_needs_the_code_for_that_very_package(aiko, tablet):
    aiko.core("offer", version="9.0.0", commit="c" * 40, sha256="a" * 64)
    assert aiko.core("confirmed", sha256="a" * 64)["ok"] is False
    refused(tablet.prove, "update", WRONG, which="a" * 64)
    assert aiko.core("confirmed", sha256="a" * 64)["ok"] is False
    tablet.prove("update", CODE, which="a" * 64)
    assert aiko.core("confirmed", sha256="a" * 64)["ok"] is True
    assert aiko.core("confirmed", sha256="b" * 64)["ok"] is False


def test_erased_only_on_the_home_computer_and_then_nothing_is_left(aiko, tablet):
    assert refused(tablet.ask, "erase").reason == "device"
    aiko.page("", here=True).ask("erase")
    assert aiko.store.kept == {} and aiko.core("names")["ok"] == []


def test_a_value_left_in_aikos_files_is_told_of_and_not_repeated(aiko, tablet):
    (aiko.home / "logs" / "bot.log").write_text(f"said {VALUE} once", "utf-8")
    begin(aiko)
    tablet.give(CODE)
    until = time.monotonic() + 20
    while not (found := [line for line in aiko.passed if "is on the disk" in line]):
        assert time.monotonic() < until
        time.sleep(0.05)
    assert found[0].startswith("WARNING") and "bot.log x1" in found[0]
    assert VALUE not in found[0]


def test_the_page_can_send_nothing_anywhere_by_itself():
    from aiko_vault.pages import page

    html = page()
    assert "default-src 'none'" in html and "connect-src" not in html
    assert not re.search(r"\bfetch\(|XMLHttp|WebSocket|innerHTML|localStorage|https?:", html)
