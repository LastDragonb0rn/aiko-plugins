"""Which secret the owner's words name."""

import pytest

from aiko_vault.vault_names import best, mentions

ATTIC = "пароль от чердака"


def found(asked: str, *names: str) -> str | None:
    index = best(asked, list(names))
    return None if index is None else names[index]


@pytest.mark.parametrize(
    "asked",
    ["пароль от бункера", "пароль бункера", "код от подвала", "бункер", "password for the bunker"],
)
def test_what_the_vault_does_not_have_is_not_another_secret(asked):
    assert found(asked, ATTIC) is None
    assert found(asked, "пароль") is None


@pytest.mark.parametrize(
    ("asked", "name"),
    [
        ("пароль от чердака", ATTIC),
        ("Пароль чердак", ATTIC),
        ("код от чердака", ATTIC),
        ("пожалуйста, мой пароль от чердака", ATTIC),
        ("пароль", ATTIC),
        ("код от домофона", "код домофона"),
        ("код к домофону", "Код домофона"),
        ("пароль", "пароль"),
        ("пинкод карты", "ПИН-код карты"),
        ("пароль от вайфая", "пароль Wi-Fi"),
        ("пароль от нетфликса", "Netflix"),
        ("пароль от рабочей почты", "рабочая почта"),
        ("пин визы", "PIN Visa"),
        ("contraseña del correo", "Contraseña correo"),
    ],
)
def test_the_words_people_say_find_their_secret(asked, name):
    assert found(asked, name) == name


def test_a_word_too_many_or_another_number_finds_nothing():
    assert found("код квартиры 7", "код квартиры 5") is None
    assert found("пароль от дачной почты", "пароль от почты") is None


def test_among_several_the_closest_or_none():
    assert found("пароль", ATTIC, "пароль от почты") is None
    assert found("пароль", ATTIC, "пароль") == "пароль"
    assert found("код домофона", "код домофона на даче", "код домофона") == "код домофона"
    assert found("пин карты", "пароль от карты", "пин от карты") == "пин от карты"
    assert found("код", ATTIC, "код домофона") == "код домофона"
    assert found("", ATTIC) is None and found("скажи", ATTIC) is None


def test_a_sentence_is_about_a_secret_by_its_own_word_or_its_kind_alone():
    for said in ("Скажи пароль от чердака", "а что там с чердаком", "повтори пароль ещё раз"):
        assert mentions(said, ATTIC), said
    for said in ("Скажи пароль от бункера", "Как дела?", "Приготовь ужин от души", ""):
        assert not mentions(said, ATTIC), said
