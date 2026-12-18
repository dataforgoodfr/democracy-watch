"""Types du moteur et port `Action`. Aucun I/O, aucune source de données.

Un article est une suite de lignes. Un amendement cite les alinéas du texte initial : chaque ligne
garde donc sa place (`slot`) par rapport à eux, et une ligne retirée reste dans la suite.
"""

import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from dataclasses import dataclass, replace
from difflib import SequenceMatcher
from enum import StrEnum
from typing import Protocol

BEFORE, SELF, AFTER = 0, 1, 2


@dataclass(frozen=True)
class Line:
    key: int
    slot: tuple[int, int]  # (alinéa d'origine, BEFORE, SELF ou AFTER)
    text: str | None


type Article = tuple[Line, ...]


def article_of(texts: Iterable[str]) -> Article:
    """L'article tel qu'il est avant tout amendement."""
    return tuple(Line(key, (key + 1, SELF), text) for key, text in enumerate(texts))


def insert(article: Article, slot: tuple[int, int], texts, first: bool = False) -> Article:
    """Ajoute des lignes à la fin (ou au début) d'une place."""
    bisect = bisect_left if first else bisect_right
    index = bisect(article, slot, key=lambda line: line.slot)
    added = tuple(Line(len(article) + rank, slot, text) for rank, text in enumerate(texts))

    return article[:index] + added + article[index:]


def originals(article: Article) -> list[Line]:
    """Les alinéas du texte initial, ceux que citent les amendements."""
    return [line for line in article if line.slot[1] == SELF]


def positions(alineas: tuple[int, ...], size: int) -> list[int]:
    """Les numéros d'alinéa, comptés depuis la fin s'ils sont négatifs ; lève Refusal."""
    numbers = [n if n > 0 else size + n + 1 for n in alineas]
    if not all(1 <= n <= size for n in numbers):
        raise Refusal(Reason.OUT_OF_RANGE)
    return numbers


def rewrite(article: Article, texts: dict[int, str | None]) -> Article:
    """L'article où les lignes de `texts` (par clé) ont un nouveau texte ; None les retire."""
    return tuple(
        replace(line, text=texts[line.key]) if line.key in texts else line for line in article
    )


class Reason(StrEnum):
    """Pourquoi un amendement n'est pas appliqué."""

    NOT_UNDERSTOOD = "non_compris"
    UNKNOWN_ARTICLE = "article_introuvable"
    OUT_OF_RANGE = "cible_introuvable"
    TARGET_GONE = "cible_disparue"
    QUOTE_MISSING = "citation_absente"
    QUOTE_MULTIPLE = "citation_multiple"
    INCONSISTENT = "bloc_incoherent"
    SUBAMENDED = "sous_amende"
    SUB_AMENDMENT = "sous_amendement"


class Refusal(Exception):
    """On refuse plutôt que de deviner."""

    def __init__(self, reason: Reason):
        super().__init__(reason)
        self.reason = reason


class Action(Protocol):
    """Port : une modification élémentaire demandée par un amendement."""

    def apply(self, article: Article) -> Article:
        """Le nouvel article ; lève Refusal."""
        ...


@dataclass(frozen=True)
class Amendment:
    uid: str
    label: str
    lines: tuple[str, ...]
    adopted: bool = False
    parent_uid: str | None = None
    decided_at: str | None = None
    discussion_rank: str | None = None
    series: str | None = None

    @property
    def chronology(self) -> tuple[str, str, str]:
        """L'ordre du vote : date, rang, puis identifiant. Total, il ne dépend jamais de l'ordre
        dans lequel les amendements arrivent."""
        return self.decided_at or "~", self.discussion_rank or "~", self.uid

    @property
    def vote(self) -> tuple:
        """Ce qui fait un seul vote de plusieurs amendements : leur série, sinon leur texte."""
        return (self.series,) if self.series else (self.label, self.lines)


def tokens(text: str | None) -> list[str]:
    """Les mots et signes d'un texte, avec les espaces qui les précèdent."""
    return re.findall(r"\s*(?:\w+|[^\w\s])|\s+", text or "")


@dataclass(frozen=True)
class Row:
    """Une ligne d'un diff d'article."""

    alinea: int | None
    before: str | None
    after: str | None

    @property
    def segments(self) -> list[tuple[str, str]]:
        """La différence mot à mot : « = » gardé, « - » retiré, « + » ajouté."""
        old, new = tokens(self.before), tokens(self.after)

        segments = []
        for tag, i, j, k, m in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag == "equal":
                segments.append(("=", "".join(old[i:j])))
                continue
            if i < j:
                segments.append(("-", "".join(old[i:j])))
            if k < m:
                segments.append(("+", "".join(new[k:m])))

        return segments


@dataclass(frozen=True)
class Patch:
    """L'effet d'un amendement sur un article : un diff, ou un refus."""

    uid: str
    article: str | None
    rows: tuple[Row, ...] = ()
    reason: Reason | None = None
    instruction: str = ""
    subamended: bool = False
    subamendments: tuple[str, ...] = ()


def diff(old: Article, new: Article) -> tuple[Row, ...]:
    """Compare deux états d'un même article, `new` étant issu de `old`."""
    previous = {line.key: line.text for line in old}

    return tuple(
        Row(line.slot[0] if line.slot[1] == SELF else None, previous.get(line.key), line.text)
        for line in new
        if previous.get(line.key) or line.text
    )
