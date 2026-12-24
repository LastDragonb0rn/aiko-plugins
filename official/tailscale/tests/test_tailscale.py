"""The Tailscale plugin: a third party said first, a guide, changes only at the home PC."""

import asyncio
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "official_tailscale", ROOT / "server" / "tailscale_away" / "__init__.py"
)
ts = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ts)
PAGE = (ROOT / "server" / "tailscale_away" / "page.html").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    ts._reset_for_tests()

    async def missing():
        return {
            "installed": False,
            "running": False,
            "needs_login": False,
            "name": None,
            "addresses": [],
        }

    monkeypatch.setattr(ts, "status", missing)
    yield
    ts._reset_for_tests()


def test_it_offers_one_app_in_every_language():
    from aiko.sdk import PluginConfig, PluginContext

    ctx = PluginContext(plugin_id="tailscale", config=PluginConfig())
    ts.register(ctx)
    assert set(ctx.apps) == {"away"}
    assert set(ctx.apps["away"].title) == {"en", "uk", "ru", "es", "ja"}


def test_status_reads_tailscale():
    raw = json.dumps(
        {
            "BackendState": "Running",
            "Self": {"DNSName": "dom.tail1.ts.net.", "TailscaleIPs": ["100.1.2.3"]},
        }
    )
    assert ts.parse_status(raw) == {
        "running": True,
        "needs_login": False,
        "name": "dom.tail1.ts.net",
        "addresses": ["100.1.2.3"],
    }
    assert (
        ts.parse_status(json.dumps({"BackendState": "NeedsLogin"}))["needs_login"]
        is True
    )


def test_a_phone_cannot_install_or_sign_in(monkeypatch):
    """TS3: only the app on the home computer changes it (SDK 1.27 `here`)."""
    started = []
    monkeypatch.setattr(ts, "start", lambda op: started.append(op))
    for op in ("install", "login"):
        assert asyncio.run(
            ts.call({"op": op, "from": {"id": "owner", "here": False}})
        ) == {"problem": "home-only"}
        assert asyncio.run(
            ts.call({"op": op, "from": {"id": "guest:1", "owner": False}})
        ) == {"problem": "home-only"}
    assert started == []
    state = asyncio.run(
        ts.call({"op": "state", "from": {"id": "owner", "here": False}})
    )
    assert state["here"] is False and state["installed"] is False


def test_the_home_computer_installs_or_gets_the_download_page(monkeypatch):
    started = []
    monkeypatch.setattr(ts, "start", lambda op: started.append(op))
    monkeypatch.setattr(ts, "can_install", lambda: False)
    assert asyncio.run(ts.call({"op": "install", "from": {"here": True}})) == {
        "download": ts.DOWNLOAD
    }
    monkeypatch.setattr(ts, "can_install", lambda: True)
    asyncio.run(ts.call({"op": "install", "from": {"here": True}}))
    asyncio.run(ts.call({"op": "login", "from": {"here": True}}))
    assert started == ["install", "login"]


def test_the_sign_in_page_is_found_in_what_tailscale_prints():
    job = ts.Job("login")
    job.log = ["To authenticate, visit:", "", "\thttps://login.tailscale.com/a/1f2e3d"]
    assert job.view()["login_url"] == "https://login.tailscale.com/a/1f2e3d"


def test_the_page_says_it_is_a_third_party_and_waits_for_i_understand():
    """TS1: the note, its links, and the install button disabled until ticked."""
    assert "go.disabled = now === 'missing' && !understood" in PAGE
    for url in (
        "https://tailscale.com/legal/terms",
        "https://tailscale.com/privacy-policy",
        "https://login.tailscale.com/start",
        "https://tailscale.com/download",
    ):
        assert url in PAGE
    assert "aiko.open" in PAGE


def test_every_language_has_every_word():
    """TS4: the five languages carry the same keys."""
    blocks = re.findall(r"\n    (en|uk|ru|es|ja): \{(.*?)\n    \},", PAGE, re.DOTALL)
    keys = {lang: set(re.findall(r"(\w+): ['\"]", body)) for lang, body in blocks}
    assert set(keys) == {"en", "uk", "ru", "es", "ja"}
    assert all(k == keys["en"] for k in keys.values())
    assert "Tailscale Inc." in PAGE
