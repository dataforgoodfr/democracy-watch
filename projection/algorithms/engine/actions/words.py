"""Les actions sur des mots, à l'intérieur d'un ou plusieurs alinéas d'origine."""

import re
from dataclasses import dataclass

from projection.algorithms.engine.domain import (
    Article,
    Reason,
    Refusal,
    originals,
    positions,
    rewrite,
)
from projection.algorithms.engine.writing import (
    HEAD_WORD,
    bounds,
    closing_quote,
    occurrences,
    pick,
    sentences,
    splice,
)

type Span = tuple[int, int]
type Change = tuple[int, int, str]


def inner_end(text: str, start: int, end: int) -> int:
    """La fin « à l'intérieur » d'un passage précède sa ponctuation."""
    return start + len(re.sub(r"\s*[.;:]$", "", text[start:end]))


@dataclass(frozen=True)
class WordAction:
    """Modifie des mots dans un ou plusieurs alinéas ; chaque sous-classe dit quel passage et par
    quoi le remplacer (`change`).

    Le passage se cherche dans la partie modifiable de l'alinéa, réduite à la phrase visée ; une
    ancre le situe plus précisément.
    """

    alineas: tuple[int, ...]
    sentence: int | None
    anchor: str | None
    rank: int | None

    def change(self, text: str, found: Span | None, start: int, end: int) -> Change:
        """Le passage à remplacer et son nouveau texte ; `found` est la position de l'ancre."""
        raise NotImplementedError

    def default_alinea(self, size: int) -> int:
        """L'alinéa visé quand ni numéro ni ancre ne le désignent."""
        return size

    def edit(self, text: str) -> str:
        start, end = bounds(text)

        if self.sentence is not None:
            if (sentence := pick(sentences(text), self.sentence)) is None:
                raise Refusal(Reason.OUT_OF_RANGE)
            start, end = max(start, sentence[0]), min(end, sentence[1])

        match = None
        if self.anchor is not None:
            # Hors phrase désignée, l'ancre se cherche dans tout l'alinéa, guillemets compris.
            scope = (start, end) if self.sentence is not None else (0, len(text))
            found = occurrences(text, self.anchor, *scope)
            if self.rank is None and len(found) > 1:
                raise Refusal(Reason.QUOTE_MULTIPLE)
            if (match := pick(found, self.rank or 1)) is None:
                raise Refusal(Reason.QUOTE_MISSING)

        first, last, new = self.change(text, match, start, end)
        if first == last == start and new.endswith(","):
            text = text[:start] + re.sub(HEAD_WORD, lambda m: m[0].lower(), text[start:])

        return splice(text, first, last, new)

    def apply(self, article: Article) -> Article:
        lines = originals(article)
        numbers = positions(self.alineas, len(lines))

        if not numbers:
            if self.sentence is not None and len(lines) > 1:
                raise Refusal(Reason.OUT_OF_RANGE)
            if self.anchor is None:
                numbers = [self.default_alinea(len(lines))]
            else:
                numbers = [
                    n
                    for n, line in enumerate(lines, 1)
                    if line.text and occurrences(line.text, self.anchor, 0, len(line.text))
                ]
                if len(numbers) != 1:
                    raise Refusal(Reason.QUOTE_MULTIPLE if numbers else Reason.QUOTE_MISSING)

        changed = {}
        for number in numbers:
            line = lines[number - 1]
            if line.text is None:
                raise Refusal(Reason.TARGET_GONE)
            changed[line.key] = self.edit(line.text)

        return rewrite(article, changed)


@dataclass(frozen=True)
class ReplaceWords(WordAction):
    """Remplace l'ancre ; sans ancre, tout le passage visé (une phrase)."""

    new: str

    def change(self, text, found, start, end):
        return *(found or (start, end)), self.new


@dataclass(frozen=True)
class DeleteWords(WordAction):
    """Supprime l'ancre ; sans ancre, tout le passage visé (une phrase)."""

    def change(self, text, found, start, end):
        return *(found or (start, end)), ""


@dataclass(frozen=True)
class InsertWords(WordAction):
    """Ajoute des mots avant ou après l'ancre ; sans ancre, au bord du passage.

    Sans ancre, `before` et `start` insèrent au début, `after` après la ponctuation finale (une
    phrase nouvelle), `end` avant elle (des mots).
    """

    new: str
    side: str

    def default_alinea(self, size):
        return 1 if self.side in ("before", "start") else size

    def change(self, text, found, start, end):
        if found:
            point = found[0] if self.side == "before" else found[1]
        else:
            point = {"before": start, "start": start, "after": end}.get(
                self.side, inner_end(text, start, end)
            )

        return point, point, self.new


def tail(text: str, found: Span | None, start: int, end: int) -> tuple[int, int, int]:
    """Après l'ancre : le début de la fin, sa borne avec et sans la ponctuation finale."""
    assert found
    inner = inner_end(text, start, end)

    # La fin d'un passage cité s'arrête au » qui le ferme.
    if (stop := closing_quote(text, found[1])) is not None:
        end, inner = stop, inner_end(text, 0, len(text[:stop].rstrip()))

    return found[1], end, inner


@dataclass(frozen=True)
class RewriteTail(WordAction):
    """Réécrit tout ce qui suit l'ancre, ponctuation finale comprise."""

    new: str

    def change(self, text, found, start, end):
        first, last, _ = tail(text, found, start, end)
        return first, last, self.new


@dataclass(frozen=True)
class DeleteTail(WordAction):
    """Supprime ce qui suit l'ancre ; la ponctuation finale reste."""

    def change(self, text, found, start, end):
        first, _, inner = tail(text, found, start, end)
        return first, inner, ""
