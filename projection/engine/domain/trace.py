"""Sortie du moteur : trace par instruction, texte d'un article, issue de chaque amendement."""

import dataclasses

from engine.domain.operation import Operation
from engine.domain.refusal import Reason
from engine.domain.tolerance import Tolerance
from engine.domain.tree import Paragraph


@dataclasses.dataclass(frozen=True)
class Instruction:
    """Une instruction lue : son action (`operation`), ou la raison de son refus."""

    text: str
    operation: Operation | None = None
    reason: Reason | None = None
    detail: str = ""
    # palier de tolérance qui a retrouvé les mots cités ; hors comparaison (affichage)
    tolerance: Tolerance | None = dataclasses.field(default=None, compare=False)


@dataclasses.dataclass(frozen=True)
class Result:
    """Texte résultant d'un article. `number` None : article créé, pas encore numéroté.

    `deleted` : article supprimé, `lines` est alors vide. `paragraphs` : les mêmes alinéas, avec
    l'identifiant et l'origine de chaque mot. Ils ne comptent pas dans la comparaison.
    """

    number: str | None
    lines: tuple[str, ...]
    deleted: bool = False
    paragraphs: tuple[Paragraph, ...] = dataclasses.field(default=(), compare=False)


@dataclasses.dataclass(frozen=True)
class Projection:
    """Issue d'un amendement : appliqué (`result`, l'effet qu'il a seul), ou refusé."""

    amendment: str  # numéro de l'amendement, pour l'affichage
    article: str | None
    result: Result | None
    reason: Reason | None
    detail: str
    instructions: tuple[Instruction, ...]

    @property
    def applied(self) -> bool:
        """Vrai si l'amendement est appliqué (un résultat, pas de refus)."""
        return self.result is not None


@dataclasses.dataclass(frozen=True)
class StepProjection:
    """Sortie du moteur pour les amendements d'une étape.

    `projections` : une par amendement, dans l'ordre d'entrée. `articles` : le texte des articles
    qu'au moins un amendement modifie, dans l'ordre du texte, puis les articles créés. Un
    amendement refusé n'empêche pas les autres de s'appliquer.
    """

    projections: tuple[Projection, ...]
    articles: tuple[Result, ...]
