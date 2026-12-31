"""Which kept secret the owner's words name.

«Пароль от бункера» is not «пароль от чердака»: that both are passwords says
nothing, so only the words that tell secrets apart count. When the owner named
something the vault does not have, nothing is found, rather than the nearest one.
"""

from __future__ import annotations

import re

# What a secret is, not which one it is. Words people say, so in their languages.
KINDS = frozenset(
    "код пароль пин пинкод ключ секрет шифр "
    "гасло пароля таємниця "
    "code password passcode passphrase pin pincode key secret "
    "contraseña clave código secreto".split()
)
# Between a kind and what it opens.
_OF = frozenset("от для к від до of for to from de del para".split())
_FILLER = _OF | frozenset(
    "на в во у с и мой моя моё мое мои моего моей наш наша наше наши нашего нашей "
    "свой своя своего своей этот тот пожалуйста "
    "мій моє мого моєї наше нашого нашої з та будь ласка "
    "the a an my our on in at please el la los las mi mis en y por favor".split()
)
_CYRILLIC = re.compile(r"[а-яёіїєґ]+")
_LATIN = re.compile(r"[a-z]+")
# How a Latin name sounds, letter by letter; what is left out are vowels.
_SOUNDS = [
    ("sh", "ш"), ("ch", "ч"), ("ph", "ф"), ("ck", "к"), ("x", "кс"), ("qu", "кв"),
    *zip("bcdfghjklmnpqrstvwz", "бкдфгхжклмнпкрстввс", strict=True),
]  # fmt: skip


def words(text: str) -> list[str]:
    """The words in their order; «Wi-Fi» and «пин-код» are one word each."""
    text = re.sub(r"(?<=\w)[-‑](?=\w)", "", text.lower()).replace("ё", "е")
    return re.findall(r"\w+", text)


def _skeleton(word: str) -> str:
    """The consonants a word is heard by, the same for «Netflix» and «нетфликса»."""
    if _LATIN.fullmatch(word):
        for latin, sound in _SOUNDS:
            word = word.replace(latin, sound)
        word = re.sub(r"[a-z]", "", word)
    else:
        word = re.sub(r"(?<=\w{4})(ом|ем|ами|ам)$", "", word).replace("з", "с")
        word = re.sub(r"[аеиоуыэюяйьъіїє]", "", word)
    return re.sub(r"(.)\1+", r"\1", word)


def same_word(a: str, b: str) -> bool:
    """One word in two forms («чердак», «чердака»), or a name in two alphabets."""
    if a == b:
        return True
    if _CYRILLIC.fullmatch(a) and _CYRILLIC.fullmatch(b):
        shorter = min(len(a), len(b))
        common = next((i for i in range(shorter) if a[i] != b[i]), shorter)
        ending = max(len(a), len(b)) - common
        stem = shorter - 2 if shorter >= 7 else shorter - 1 if shorter > 3 else shorter
        return common >= max(3, stem) and ending <= (3 if shorter > 3 else 2)
    if (_CYRILLIC.fullmatch(a) and _LATIN.fullmatch(b)) or (
        _LATIN.fullmatch(a) and _CYRILLIC.fullmatch(b)
    ):
        heard = _skeleton(a)
        return len(heard) >= 2 and heard == _skeleton(b)
    return False


def _in(word: str, others) -> bool:
    return any(same_word(word, other) for other in others)


def _kinds(said: list[str]) -> list[str]:
    return [word for word in said if _in(word, KINDS)]


def _telling(said: list[str]) -> list[str]:
    """The words that say which secret it is."""
    return [word for word in said if word not in _FILLER and not _in(word, KINDS)]


def best(asked: str, names: list[str]) -> int | None:
    """Which of `names` was asked for; None for none of them, or for more than one."""
    said = words(asked)
    telling, kinds = _telling(said), _kinds(said)
    scored = []
    for index, name in enumerate(names):
        kept = words(name)
        if said and said == kept:
            return index
        if not all(_in(word, kept) for word in telling):
            continue
        same_kind = sum(_in(word, kept) for word in kinds)
        if not telling and not same_kind:
            continue
        # The fewer words of the name went unsaid, the better.
        unsaid = sum(not _in(word, said) for word in _telling(kept))
        scored.append(((-unsaid, same_kind), index))
    scored.sort(reverse=True)
    if not scored or (len(scored) > 1 and scored[0][0] == scored[1][0]):
        return None
    return scored[0][1]


# Words with which people ask to hear it, not to see it.
_ALOUD = re.compile(
    r"(?<!\w)(?:вслух|вголос|уголос|озвуч\w*|произнес\w*|продикту\w*|зачитай\w*)"
    r"|\b(?:aloud|out loud|dictate|read it out)\b"
    r"|\b(?:en voz alta|d[ií]ctame\w*)\b|声に出し|読み上げ",
    re.IGNORECASE,
)
# «Не вслух», «не надо вслух», «don't say it out loud»: then it is only shown.
_NOT_ALOUD = re.compile(
    r"(?<!\w)(?:не|not|don'?t|no)\s+"
    # Only words of that very order between: «не вижу экран, скажи вслух» asks for it.
    r"(?:(?:надо|нужно|треба|говори\w*|произноси\w*|читай|кажи|say|read|it|lo|digas?|leas?)\s+){0,3}"
    r"(?:" + _ALOUD.pattern + ")"
    r"|(?:声に出さ|読み上げ(?:ない|ず))",
    re.IGNORECASE,
)


def asks_aloud(said: str) -> bool:
    """Whether they asked to hear the secret: their words decide it, not the brain."""
    return bool(_ALOUD.search(said)) and not _NOT_ALOUD.search(said)


def about_a_secret(said: str, name: str) -> bool:
    """Whether a sentence may ask for a secret at all, whatever the vault holds.

    `name` is what the brain took it for, so the answer tells nobody what is kept.
    """
    return bool(_kinds(words(said))) or mentions(said, name)


def mentions(said: str, name: str) -> bool:
    """Whether a whole sentence may be about the secret called `name`.

    Its own word is there, or only the kind («repeat the code») with nothing
    after it that names another one («the password for the bunker»).
    """
    heard, kept = words(said), words(name)
    if any(_in(word, heard) for word in _telling(kept)):
        return True
    if not any(_in(word, kept) for word in _kinds(heard)):
        return False
    after = zip(heard, heard[1:], heard[2:], strict=False)
    return not any(_in(kind, KINDS) and of in _OF for kind, of, _ in after)
