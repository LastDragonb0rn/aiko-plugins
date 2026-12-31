"""Core looks on its own disk for the secret it just gave."""

import json
import sqlite3

import pytest
from loguru import logger

from aiko_vault import vault_traces as traces

VALUE = "Zq7-«ключ»-4821"


@pytest.fixture
def home(tmp_path):
    (tmp_path / "logs").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "logs" / "aiko.log").write_text("nothing here, Zq7 and 4821 apart\n")
    return tmp_path


def found(home, value=VALUE):
    where, _, _ = traces.find_traces(value, [home])
    return {path.replace("\\", "/").rsplit("/", 1)[-1]: count for path, count in where.items()}


def test_a_clean_disk_is_clean_and_every_way_of_keeping_it_is_found(home):
    assert found(home) == {}
    (home / "logs" / "a.log").write_text(f"said {VALUE}, then {VALUE}.", encoding="utf-8")
    (home / "chat.jsonl").write_text(json.dumps({"text": VALUE}) + "\n")
    (home / "wide.txt").write_bytes(VALUE.encode("utf-16-le"))
    with sqlite3.connect(home / "data" / "memory.db") as db:
        db.execute("create table facts (text)")
        db.execute("insert into facts values (?)", (f"код {VALUE}",))
    assert found(home) == {"a.log": 2, "chat.jsonl": 1, "wide.txt": 1, "memory.db": 1}


def test_one_across_two_pieces_is_found_once(home, monkeypatch):
    monkeypatch.setattr(traces, "_CHUNK", 64)
    for before in range(140):
        (home / "a.log").write_text(" " * before + VALUE + " " * 200, encoding="utf-8")
        assert found(home) == {"a.log": 1}, before


def test_a_number_inside_a_longer_one_is_not_it(home):
    (home / "a.log").write_text("port 48211, id a4821, 0.4821, PIN 4821.")
    assert found(home, "4821") == {"aiko.log": 1, "a.log": 1}


def test_the_log_says_where_and_never_what(home, monkeypatch):
    lines = []
    sink = logger.add(lambda m: lines.append(str(m)), level="INFO", diagnose=False)
    monkeypatch.setattr(traces, "places", lambda: [home])
    try:
        for text in ("clean", VALUE):
            (home / "a.log").write_text(text, encoding="utf-8")
            traces._running.acquire()
            traces._look(VALUE)
    finally:
        logger.remove(sink)
    assert "in none of our files (2 files read, 0 not)" in lines[0]
    assert "a.log x1" in lines[1] and VALUE not in "".join(lines)


def test_two_searches_do_not_run_at_once(monkeypatch):
    started = []
    monkeypatch.setattr(traces.threading, "Thread", lambda **kw: started.append(kw) or _Still())
    traces.look_for_traces(VALUE)
    traces.look_for_traces(VALUE)
    traces._running.release()
    assert len(started) == 1


class _Still:
    def start(self):
        pass


def test_the_search_makes_way_for_a_conversation(home, monkeypatch):
    """In one go it made the voice check beside it ten times slower."""
    rests = []
    monkeypatch.setattr(traces, "places", lambda: [home])
    monkeypatch.setattr(traces.time, "sleep", rests.append)
    ticks = iter(range(10_000))
    monkeypatch.setattr(traces.time, "perf_counter", lambda: float(next(ticks)))
    (home / "a.log").write_bytes(b"x" * (3 * traces._CHUNK))
    traces._running.acquire()
    traces._look(VALUE)
    assert len(rests) == 4 and min(rests) >= 3.0  # three times as long as it worked
    assert traces._CHUNK <= 256 * 1024
