"""Les modifications élémentaires, une classe par action. Chacune réalise le port `Action`."""

import re
from dataclasses import dataclass, replace

from projection.algorithms.engine.domain import (
    AFTER,
    BEFORE,
    SELF,
    Article,
    Line,
    Reason,
    Refusal,
    insert,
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


def originals(article: Article) -> list[Line]:
    """Les alinéas du texte initial, ceux que citent les amendements."""
    return [line for line in article if line.slot[1] == SELF]


def positions(alineas: tuple[int, ...], size: int) -> list[int]:
    """Les numéros d'alinéa, comptés depuis la fin s'ils sont négatifs."""
    numbers = [n if n > 0 else size + n + 1 for n in alineas]
    if not all(1 <= n <= size for n in numbers):
        raise Refusal(Reason.OUT_OF_RANGE)
    return numbers


def rewrite(article: Article, texts: dict[int, str | None]) -> Article:
    """Change le texte des lignes désignées par leur clé."""
    return tuple(
        replace(line, text=texts[line.key]) if line.key in texts else line for line in article
    )


def inner_end(text: str, start: int, end: int) -> int:
    """La fin « à l'intérieur » d'un passage précède sa ponctuation."""
    return start + len(re.sub(r"\s*[.;:]$", "", text[start:end]))


@dataclass(frozen=True)
class WordAction:
    """Modifie des mots dans un ou plusieurs alinéas ; chaque sous-classe dit quel passage."""

    alineas: tuple[int, ...]  # vide : à trouver dans l'article
    sentence: int | None  # rang de la phrase visée
    anchor: str | None  # mots cités qui situent la modification
    rank: int | None  # occurrence de l'ancre
    new: str

    def span(self, text: str, found: tuple[int, int] | None, start: int, end: int):
        """Le passage à remplacer ; `found` est la position de l'ancre."""
        raise NotImplementedError

    def default_alinea(self, size: int) -> int:
        """L'alinéa visé quand ni numéro ni ancre ne le désignent."""
        return size

    def edit(self, text: str) -> str:
        """L'alinéa modifié."""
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
        span = self.span(text, match, start, end)
        if span == (start, start) and self.new.endswith(","):
            text = text[:start] + re.sub(HEAD_WORD, lambda m: m[0].lower(), text[start:])
        return splice(text, *span, self.new)

    def apply(self, article: Article) -> Article:
        lines = originals(article)
        numbers = positions(self.alineas, len(lines))
        if not numbers:
            if self.sentence is not None and len(lines) > 1:
                raise Refusal(Reason.OUT_OF_RANGE)
            if self.anchor is None:
                numbers = [self.default_alinea(len(lines))]
            else:
                # L'ancre ne doit se trouver que dans un seul alinéa de l'article.
                numbers = [
                    n
                    for n, line in enumerate(lines, 1)
                    if line.text and occurrences(line.text, self.anchor, 0, len(line.text))
                ]
                if len(numbers) != 1:
                    raise Refusal(Reason.QUOTE_MULTIPLE if numbers else Reason.QUOTE_MISSING)
        # Plusieurs alinéas désignés : la modification doit réussir dans chacun.
        changed = {}
        for number in numbers:
            line = lines[number - 1]
            if line.text is None:
                raise Refusal(Reason.TARGET_GONE)
            changed[line.key] = self.edit(line.text)
        return rewrite(article, changed)


@dataclass(frozen=True)
class Replace(WordAction):
    """Remplace ou supprime l'ancre ; sans ancre, tout le passage visé."""

    def span(self, text, found, start, end):
        return found or (start, end)


@dataclass(frozen=True)
class Insert(WordAction):
    """Ajoute des mots avant ou après l'ancre, au début ou à la fin du passage."""

    side: str  # before, after, start, end

    def default_alinea(self, size):
        return 1 if self.side in ("before", "start") else size

    def span(self, text, found, start, end):
        if found:
            point = found[0] if self.side == "before" else found[1]
        else:
            points = {"before": start, "start": start, "after": end}
            point = points[self.side] if self.side in points else inner_end(text, start, end)
        return point, point


@dataclass(frozen=True)
class ReplaceTail(WordAction):
    """Réécrit ou supprime tout ce qui suit l'ancre."""

    def span(self, text, found, start, end):
        assert found  # une fin se désigne toujours par une ancre
        last = found[1]
        inner = inner_end(text, start, end)
        # La fin d'un passage cité s'arrête au » qui le ferme.
        if (stop := closing_quote(text, last)) is not None:
            end, inner = stop, inner_end(text, 0, len(text[:stop].rstrip()))
        return last, end if self.new else inner


@dataclass(frozen=True)
class InsertLines:
    """Ajoute des alinéas avant ou après un alinéa, ou aux bords de l'article."""

    alineas: tuple[int, ...]
    side: str  # before, after, start, end
    lines: tuple[str, ...]

    def apply(self, article: Article) -> Article:
        size = len(originals(article))
        numbers = positions(self.alineas, size)
        if len(numbers) > 1:
            raise Refusal(Reason.INCONSISTENT)
        numbers = numbers or list(range(1, size + 1))
        if self.side in ("before", "start"):
            return insert(article, (numbers[0], BEFORE), self.lines)
        return insert(article, (numbers[-1], AFTER), self.lines)


@dataclass(frozen=True)
class ReplaceLines:
    """Réécrit ou supprime des alinéas ; sans numéro, l'article entier."""

    alineas: tuple[int, ...]
    lines: tuple[str, ...]  # vide : suppression

    def apply(self, article: Article) -> Article:
        targets = originals(article)
        numbers = positions(self.alineas, len(targets))
        if self.lines and numbers and numbers != list(range(numbers[0], numbers[-1] + 1)):
            raise Refusal(Reason.INCONSISTENT)
        if self.lines and any(targets[n - 1].text is None for n in numbers):
            raise Refusal(Reason.TARGET_GONE)
        # Sans numéro, les ajouts précédents disparaissent aussi.
        gone = [targets[n - 1] for n in numbers] if numbers else article
        article = rewrite(article, {line.key: None for line in gone})
        # Le nouveau texte n'est plus modifiable : ce n'est pas un alinéa d'origine.
        return insert(article, (numbers[0] if numbers else 1, AFTER), self.lines, first=True)
