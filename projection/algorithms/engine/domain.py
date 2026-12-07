"""Types du moteur et port `Action`. Aucun I/O, aucune source de données.

Un article est une suite de lignes. Un amendement cite les alinéas du texte initial : chaque ligne
garde donc sa place (`slot`) par rapport à eux, et une ligne retirée reste dans la suite.
"""

import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from difflib import SequenceMatcher
from enum import StrEnum
from typing import Protocol

BEFORE, SELF, AFTER = 0, 1, 2


@dataclass(frozen=True)
class Line:
    """Une ligne d'article."""

    key: int  # identifiant dans l'article, jamais réutilisé
    slot: tuple[int, int]  # (alinéa d'origine, BEFORE, SELF ou AFTER)
    text: str | None  # None : retirée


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
    """Un amendement, tel que le moteur le lit."""

    uid: str
    label: str  # « ART. 2 », « APRÈS ART. 5 », en majuscules
    lines: tuple[str, ...]  # le dispositif, un paragraphe par ligne
    adopted: bool = False
    parent_uid: str | None = None
    decided_at: str | None = None


def tokens(text: str | None) -> list[str]:
    """Les mots et signes d'un texte, avec les espaces qui les précèdent."""
    return re.findall(r"\s*(?:\w+|[^\w\s])|\s+", text or "")


@dataclass(frozen=True)
class Row:
    """Une ligne d'un diff d'article."""

    alinea: int | None  # numéro dans le texte initial ; None : ligne ajoutée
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
    article: str | None  # None : article nouveau
    rows: tuple[Row, ...] = ()
    reason: Reason | None = None
    instruction: str = ""  # l'instruction refusée
    subamended: bool = False  # des sous-amendements adoptés ne sont pas appliqués


def diff(old: Article, new: Article) -> tuple[Row, ...]:
    """Compare deux états d'un même article, `new` étant issu de `old`."""
    previous = {line.key: line.text for line in old}
    return tuple(
        Row(line.slot[0] if line.slot[1] == SELF else None, previous.get(line.key), line.text)
        for line in new
        if previous.get(line.key) or line.text
    )
