"""Shared setup for the official plugins' own tests.

They import Aiko's plugin SDK (`aiko.sdk`), so they run in a Core checkout's
environment:

    cd <aiko>/server && PYTHONPATH=. uv run pytest <aiko-plugins>/official
"""

import pytest


@pytest.fixture(autouse=True)
def isolated_core(tmp_path_factory, monkeypatch):
    """Keep every test away from the developer's own `~/.aiko`, as Core's tests do."""
    monkeypatch.setenv("AIKO_HOME", str(tmp_path_factory.mktemp("aiko-home")))
    monkeypatch.setenv("QUIET_HOURS_ENABLED", "false")
    try:
        from companion.prefs import get_preferences
    except ImportError:  # not in a Core environment
        yield
        return
    get_preferences.cache_clear()
    yield
    get_preferences.cache_clear()
