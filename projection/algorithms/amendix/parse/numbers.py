"""Cardinaux et ordinaux français employés dans les dispositifs."""

MAX_COUNT = 99
LAST = -1
PENULTIMATE = -2

_UNITS = dict(enumerate(
    "un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split(), start=1,
))
_TENS = {
    20: "vingt", 30: "trente", 40: "quarante", 50: "cinquante", 60: "soixante", 80: "quatre-vingt",
}


def spell_count(value: int) -> str:
    """Écrit un compte de deux à quatre-vingt-dix-neuf selon les rectifications de 1990."""
    if value <= 16:
        return _UNITS[value]
    if value < 20:
        return f"dix-{_UNITS[value - 10]}"

    if value >= 80:
        base = 80
    elif value >= 60:
        base = 60
    else:
        base = value // 10 * 10

    head = _TENS[base]
    remainder = value - base
    if remainder == 0:
        return "quatre-vingts" if base == 80 else head
    separator = "-et-" if remainder in (1, 11) and base != 80 else "-"
    return f"{head}{separator}{spell_count(remainder)}"


_SPELLED_COUNTS = {spell_count(value): value for value in range(2, MAX_COUNT + 1)}


def spelled_count(word: str) -> int | None:
    """Lit un compte en lettres de deux à quatre-vingt-dix-neuf, ou renvoie None."""
    return _SPELLED_COUNTS.get(word)


_SENTENCE_ORDINALS = {
    "première": 1, "deuxième": 2, "seconde": 2, "troisième": 3,
    "quatrième": 4, "cinquième": 5, "dernière": LAST, "avant-dernière": PENULTIMATE,
}
_PARAGRAPH_ORDINALS = {
    word: number for number, word in enumerate(
        ("premier deuxième troisième quatrième cinquième sixième septième huitième neuvième dixième "
         "onzième douzième treizième quatorzième quinzième seizième dix-septième dix-huitième "
         "dix-neuvième vingtième").split(), start=1,
    )
}
_PARAGRAPH_ORDINALS.update(second=2, dernier=LAST)


def sentence_ordinal(word: str) -> int:
    """Lit un ordinal de phrase. Les rangs négatifs se comptent depuis la fin."""
    return _SENTENCE_ORDINALS[word]


def paragraph_ordinal(word: str) -> int:
    """Lit un ordinal d'alinéa. « dernier » désigne le rang −1."""
    return _PARAGRAPH_ORDINALS[word]


_MAX_NUMBER = str((1 << 62) - 1)


def bounded_number(text: str) -> int | None:
    """Lit un entier de 1 à 2⁶² − 1 écrit en chiffres décimaux sans zéro initial."""
    # Comparer les chiffres avant la conversion pour rejeter les nombres trop longs.
    if (len(text), text) > (len(_MAX_NUMBER), _MAX_NUMBER):
        return None
    if not text.isascii() or not text.isdecimal() or text[0] == "0":
        return None
    return int(text)
