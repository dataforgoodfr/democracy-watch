"""Les phrases de l'article d'origine."""

from ..layout import Range, SPACES, skip_spaces, word_character


def _capital(character: str) -> bool:
    return "A" <= character <= "Z" or ("À" <= character <= "Þ" and character != "×") or character in "ŒŸ"


def _abbreviation(text: str, first: int, dot: int) -> bool:
    start = dot
    while start > first and text[start - 1] not in SPACES:
        start -= 1
    word = text[start:dot]
    if word in {"Art", "art", "MM", "Mme", "cf"}:
        return True
    if len(word) != 1 or not "A" <= word <= "Z" or word in "IVX":
        return False
    before = text[first:start].rstrip(SPACES)
    return not before or before[-1] not in "0123456789"


def split(text: str, scope: Range) -> tuple[Range, ...]:
    """Les phrases du contenu d'un alinéa, sans ses marques de structure."""
    result: list[Range] = []
    first = i = scope.first
    while i < scope.past:
        if text[i] not in ".!?":
            i += 1
            continue
        after = i + 1
        start = skip_spaces(text, after, scope.past)
        separated = after < start < scope.past
        if separated and text[start] == "»" and not any(map(word_character, text[start:scope.past])):
            result.append(Range(first, after))
            return tuple(result)
        glued = (text[i] == "." and i > 0 and after < scope.past
                 and "a" <= text[i - 1] <= "z" and _capital(text[after]))
        if glued or (separated and _capital(text[start]) and (text[i] != "." or not _abbreviation(text, first, i))):
            result.append(Range(first, after))
            first = i = start
        else:
            i += 1
    if first < scope.past:
        result.append(Range(first, scope.past))
    return tuple(result)
