"""The same talk with the plugin in Core's real sandbox: its own process under its limits.

Needs a Core checkout: cd <aiko>/server && uv run pytest <aiko-plugins>/trials/vault-trial/tests
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("companion", reason="needs a Core checkout")

CODE, VALUE = "271828", "canary-Zq7-4821"
SERVER = Path(__file__).resolve().parents[1] / "server"


@pytest.fixture
def running(tmp_path, monkeypatch):
    monkeypatch.setenv("AIKO_HOME", str(tmp_path))
    monkeypatch.setenv("MADE_UP_TOKEN", "x")
    from companion.pluginhost.sandbox import start

    plugin = start("vault-trial", SERVER, "vault_trial:register", {})
    yield plugin
    plugin.stop()


def test_a_sealed_talk_with_a_process_of_its_own(running, pages, loop, tmp_path, monkeypatch):
    lines: list[str] = []
    send = type(running)._send
    monkeypatch.setattr(
        type(running), "_send", lambda self, m: (lines.append(json.dumps(m)), send(self, m))[1]
    )
    call = running.context.apps["trial"].call
    talk = pages(lambda request: loop.run_until_complete(call(request)))
    talk("connect")
    made = talk("share", code=CODE)
    assert talk.ask(op="setup", code=CODE, share=made["share"], value=VALUE)["ok"]
    assert talk.ask(op="open", code=CODE, share=made["share"])["value"] == VALUE

    limits = talk.ask(op="limits")
    assert {k: v for k, v in limits.items() if k != "key_store"} == {
        "own_process": "yes",
        "network": "refused",
        "aiko_files": "refused",
        "programs": "refused",
        "native_libraries": "refused",
        # Not what we want (aisuka's sandbox case): when Core closes it, this turns to "refused".
        "native_libraries_through_cffi": "allowed",
        "keys_in_environment": "none",
    }

    # What Core wrote to the process, what the page got back, what lies on the disk.
    disk = [f.read_text("utf-8", "replace") for f in tmp_path.rglob("*") if f.is_file()]
    everything = "\n".join([*lines, *talk.seen, *disk])
    assert lines
    assert CODE not in everything and VALUE not in everything and made["share"] not in everything
