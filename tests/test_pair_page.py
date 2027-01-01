"""The page an Android camera opens from the pairing code (aisuka M489)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "site/pair"


def test_the_page_can_send_nothing_anywhere():
    html = (PAGE / "index.html").read_text(encoding="utf-8")
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', html).group(1)
    assert policy.startswith("default-src 'none'; script-src 'self'; style-src 'self'")
    for file in PAGE.iterdir():
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"https?://|fetch\(|XMLHttpRequest|sendBeacon|localStorage", text), file.name


def test_an_access_key_never_goes_into_the_link():
    script = (PAGE / "pair.js").read_text(encoding="utf-8")
    assert "for (const name of ['n', 'u', 'tp', 'tk'])" in script


def test_the_page_is_published_when_it_changes():
    workflow = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    assert '"site/**"' in workflow and "cp -r site/. _site/" in workflow
