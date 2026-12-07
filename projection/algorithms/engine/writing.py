"""Règles sur les chaînes d'un alinéa : repérer des mots, des phrases, recoudre le texte."""

import re

# Typographie équivalente, caractère pour caractère : les positions restent valables.
TYPOGRAPHY = str.maketrans({"’": "'", "\xa0": " ", "\u202f": " "})
# Mots-outils qui perdent leur majuscule quand une proposition les précède.
HEAD_WORD = r"^(?:(?:Le|La|Les|Un|Une|Des|Il|Elle|Ils|Elles|Ce|Cet|Cette|Ces)\b|L(?=['’]))"
# Numérotation en tête d'alinéa : « 1° », « a bis) », « iii) », « A. – », « 1. – ».
SUFFIX = r"(?: bis| ter| quater| quinquies)?"
NUMBERING = (
    rf"(?:«\s*)?(?:(?:(?:[IVXL]+|[A-Z]{{1,2}}|\d+){SUFFIX}\.\s*[–—-]|\d+°{SUFFIX}"
    rf"|(?:[ivx]+|[a-z]{{1,2}}){SUFFIX}\))\s*)?"
)


def occurrences(text: str, anchor: str, start: int, end: int) -> list[tuple[int, int]]:
    """Positions de l'ancre dans text[start:end], sans couper un mot ni un nombre."""
    wanted = anchor.translate(TYPOGRAPHY)
    if not wanted:
        return []

    pattern = re.escape(wanted)
    if wanted[0].isalnum():
        pattern = r"(?<![\w-])(?<!\d[.,])" + pattern
    if wanted[-1].isalnum():
        pattern += r"(?![\w-])(?![.,]\d)"

    found = re.finditer(pattern, text.translate(TYPOGRAPHY))
    return [m.span() for m in found if start <= m.start() and m.end() <= end]


def sentences(text: str) -> list[tuple[int, int]]:
    """Bornes des phrases d'un alinéa."""
    breaks = list(
        re.finditer(r"(?<=[.!?])(?<!\bL\.)(?<!\bM\.)(?<!\b[Aa]rt\.)\s+(?=[A-ZÀ-ÖØ-Þ«])", text)
    )

    starts = [0, *(m.end() for m in breaks)]
    return list(zip(starts, [*(m.start() for m in breaks), len(text)], strict=True))


def bounds(text: str) -> tuple[int, int]:
    """La partie modifiable d'un alinéa : hors guillemets de citation et numérotation."""
    start = re.match(NUMBERING, text)
    assert start  # tout le motif est facultatif

    opened, shut = text.count("«"), text.count("»")
    closing = re.search(r"\s*»\s*[.;]?$", text)

    # Le dernier » ferme le texte cité s'il n'a pas d'ouvrant dans l'alinéa, ou l'initial.
    if closing and (shut > opened or (shut == opened and text.startswith("«"))):
        return start.end(), closing.start()
    return start.end(), len(text)


def closing_quote(text: str, position: int) -> int | None:
    """Le » de la citation ouverte au sein de l'alinéa autour de `position`."""
    opened = []
    for index, char in enumerate(text):
        if char == "«":
            opened.append(index)
        elif char == "»" and opened and 0 < opened.pop() < position <= index:
            return index

    return None


def splice(text: str, start: int, end: int, new: str) -> str:
    """Remplace text[start:end] par new en ajustant espaces et ponctuation."""
    left, right = text[:start].rstrip(), text[end:].lstrip()
    glued, punctuation = ("'", "’", "("), ",.)"

    if right.startswith((".", ";", ":", ",")):
        new = re.sub(r"\s*[.;:,]$", "", new)

    if new:
        joined = not left or left.endswith(glued) or new[0] in punctuation
        left += new if joined else " " + new
    elif right.startswith((".", ";")):
        left = left.removesuffix(",").rstrip()

    joined = not left or not right or right[0] in punctuation or left.endswith(glued)
    return left + ("" if joined else " ") + right


def pick(spans: list[tuple[int, int]], rank: int) -> tuple[int, int] | None:
    """Le rang-ième élément, compté depuis la fin s'il est négatif."""
    index = rank - 1 if rank > 0 else len(spans) + rank
    return spans[index] if 0 <= index < len(spans) else None
