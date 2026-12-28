"""Every game page keeps what a page of the app must keep: it is a document of its own."""

from pathlib import Path

import pytest

PAGES = sorted(Path(__file__).parent.glob("*/page/index.html"))


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parts[-3])
def test_a_held_finger_selects_no_text(page):
    """aisuka M462 (owner, 2026-12-28): holding «Повернуть» in Chess selected the word
    and opened the system's «Copy» menu. The app's own rule (M137) ends at its page."""
    css = page.read_text("utf-8")
    assert "body { user-select: none; -webkit-user-select: none; -webkit-touch-callout: none; }" in css
    assert "input, textarea { user-select: text;" in css
