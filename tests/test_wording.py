"""«Russian» here is the name of a language; the country is named nowhere.

Owner, 2026-12-29: the checkers README called its rules by that country (they
are «Eastern European draughts»), and the country must not be in the project at
all. Languages, speech models and voices are not touched. `server/tests/
test_wording.py` in aisuka is the same check.
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT = {".md", ".py", ".ts", ".tsx", ".js", ".json", ".toml", ".html", ".css", ".yml", ".yaml"}
GAMES = re.compile(
    r"\bRussian[\s-]+(?:\w+[\s-]+)?(?:draughts|checkers|rules|boards?|games?|chess|cards?|nardy|backgammon|dominoes)\b"
    r"|\bрусск\w+\s+(?:шаш|правил|нард|домино)\w*|\bросійськ\w+\s+(?:шаш|правил|нард|доміно)\w*"
    r"|\bdamas\s+rusas\b|ロシア(?:式|ン)?・?(?:チェッカー|ドラフツ)",
    re.IGNORECASE,
)
COUNTRY = re.compile(
    r"\bRussia\b|\bРосси[яиюей]\w*|\bроссийск\w*|\bРосі[яїюєй]\w*|\bRusia\b|ロシア(?!語)"
    r"|\b(?:post-)?Soviet\b|\bUSSR\b|\bСССР\b|\bMoscow\b|\bМоскв\w*|🇷🇺"
    r"|\bRussian (?:sites?|cit(?:y|ies)|compan(?:y|ies)|engines?|market|users?)\b"
)


def files():
    listed = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    for name in listed.splitlines():
        path = ROOT / name
        if path.suffix in TEXT and path.is_file() and path != Path(__file__).resolve():
            yield name, path.read_text("utf-8", errors="replace")


def test_the_country_is_named_nowhere():
    found = [f"{name}: {m.group(0)!r}" for name, text in files() for m in GAMES.finditer(text)]
    found += [f"{name}: {m.group(0)!r}" for name, text in files() for m in COUNTRY.finditer(text)]
    assert not found, "\n".join(found)


def test_the_check_sees_the_wording_it_was_made_for():
    for bad in ("Russian draughts", "(Russian rules: no need", "(Russian board)", "русские шашки"):
        assert GAMES.search(bad), bad
    for bad in ("Ukraine and Russia grew up", "Never in Russia", "post-Soviet", "в России", "у Росії", "ロシアの"):
        assert COUNTRY.search(bad), bad
    for fine in ("English, Ukrainian and Russian.", "in Russian and Ukrainian use only the present", "ロシア語", "російською"):
        assert not GAMES.search(fine) and not COUNTRY.search(fine), fine
