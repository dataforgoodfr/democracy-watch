"""Les nombres en lettres et en chiffres : les formes irrégulières et les bornes."""

import pytest

from projection.algorithms.amendix.parse.numbers import bounded_number, paragraph_ordinal, spell_count, spelled_count


@pytest.mark.parametrize(("word", "value"), [
    ("dix-sept", 17), ("vingt-et-un", 21), ("vingt-huit", 28),
    ("soixante-et-onze", 71), ("quatre-vingts", 80), ("quatre-vingt-onze", 91),
])
def test_a_count_is_spelled_and_read_the_same_way(word: str, value: int) -> None:
    assert spell_count(value) == word and spelled_count(word) == value


@pytest.mark.parametrize("word", ["vingt et un", "soixante-onze", "quatre-vingt", "cent"])
def test_other_spellings_of_a_count_are_not_read(word: str) -> None:
    assert spelled_count(word) is None


def test_paragraph_ordinals_go_up_to_twenty() -> None:
    assert (paragraph_ordinal("dix-septième"), paragraph_ordinal("vingtième")) == (17, 20)


@pytest.mark.parametrize(("text", "expected"), [
    ("4611686018427387903", (1 << 62) - 1), ("4611686018427387904", None), ("0", None), ("01", None),
    pytest.param("9" * 5000, None, id="too-long-to-convert"),
])
def test_a_number_in_digits_is_bounded(text: str, expected: int | None) -> None:
    assert bounded_number(text) == expected
