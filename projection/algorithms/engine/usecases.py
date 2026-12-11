"""Les cas d'usage : prévisualiser un amendement, rejouer les votes."""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from projection.algorithms.engine.actions import ReplaceLines, WordAction
from projection.algorithms.engine.attribution import Span, blame
from projection.algorithms.engine.domain import (
    Action,
    Amendment,
    Article,
    Patch,
    Reason,
    Refusal,
    Row,
    article_of,
    diff,
)
from projection.algorithms.engine.reading import INSTRUCTION, read, units


@dataclass(frozen=True)
class Projection:
    """Le résultat des votes."""

    articles: dict[str, Article]
    patches: tuple[Patch, ...]  # un par amendement adopté, dans l'ordre : l'historique
    initial: dict[str, Article]
    history: dict[str, list[tuple[str, Article]]]  # par article : (amendement, état obtenu)

    def blame(self, number: str) -> tuple[tuple[Span, ...], ...]:
        """Qui a écrit et retiré chaque mot de l'article."""
        return blame(self.initial[number], self.history.get(number, []))


def is_additional(label: str) -> bool:
    return bool(re.match(r"(APRÈS|AVANT) ART\.", label))


def article_number(label: str) -> str | None:
    """Le numéro de l'article visé ; None pour un article additionnel."""
    if is_additional(label):
        return None
    number = label.removeprefix("ART. ")
    return "PREMIER" if number in ("1ER", "1 ER") else number


def attempt(articles: Mapping[str, Article], amendment: Amendment) -> tuple[Patch, Article | None]:
    """Applique un amendement, tout ou rien ; rend aussi l'article modifié."""
    number = article_number(amendment.label)
    patch = Patch(amendment.uid, number)
    lines = list(amendment.lines)

    if is_additional(amendment.label):
        # Un dispositif rédigé comme une instruction n'est pas un article nouveau.
        if not lines or re.match(INSTRUCTION, units(lines)[0][0]):
            return replace(patch, reason=Reason.NOT_UNDERSTOOD), None
        return replace(patch, rows=tuple(Row(None, None, line) for line in lines)), None

    if not (base := articles.get(number or "")):
        return replace(patch, reason=Reason.UNKNOWN_ARTICLE), None

    if not lines:
        return replace(patch, reason=Reason.NOT_UNDERSTOOD), None

    article = base
    for unit in units(lines):
        try:
            if (action := read(unit, number or "")) is None:
                raise Refusal(Reason.NOT_UNDERSTOOD)
            article = action.apply(article)
        except Refusal as refusal:
            return replace(patch, reason=refusal.reason, instruction=" ".join(unit)), None

    return replace(patch, rows=diff(base, article)), article


def preview(texts: Mapping[str, Sequence[str]], amendment: Amendment) -> Patch:
    """Ce que changerait un amendement, voté ou non, sur le texte initial."""
    if amendment.parent_uid:
        return Patch(amendment.uid, None, reason=Reason.SUB_AMENDMENT)

    articles = {number: article_of(lines) for number, lines in texts.items()}
    return attempt(articles, amendment)[0]


def actions_of(amendment: Amendment, number: str) -> list[Action | None]:
    return [read(unit, number) for unit in units(list(amendment.lines))]


def replay(texts: Mapping[str, Sequence[str]], amendments: Iterable[Amendment]) -> Projection:
    """Applique les amendements adoptés dans l'ordre de leur vote."""
    initial = {number: article_of(lines) for number, lines in texts.items()}
    articles = dict(initial)
    history: dict[str, list[tuple[str, Article]]] = {}

    passed = [a for a in amendments if a.adopted]
    adopted = [a for a in passed if not a.parent_uid]
    parents = {a.parent_uid for a in passed if a.parent_uid}

    # Deux amendements identiques partagent l'article visé et le dispositif.
    subamended = {(a.label, a.lines) for a in adopted if a.uid in parents}

    closed: set[str] = set()  # articles réécrits ou supprimés en entier
    seen: set[tuple[str, tuple[str, ...]]] = set()
    patches = []

    for amendment in sorted(adopted, key=lambda a: a.decided_at or "~"):
        key = amendment.label, amendment.lines
        if key in seen:
            continue
        seen.add(key)

        number = article_number(amendment.label)
        article = None

        if number in closed:
            patch = Patch(amendment.uid, number, reason=Reason.TARGET_GONE)
        # Sous-amendés, des mots ne sont plus ceux qui ont été votés.
        elif (
            key in subamended
            and number in articles
            and all(isinstance(a, WordAction) for a in actions_of(amendment, number))
        ):
            patch = Patch(amendment.uid, number, reason=Reason.SUBAMENDED)
        else:
            patch, article = attempt(articles, amendment)

        patches.append(replace(patch, subamended=key in subamended))

        if number and article is not None:
            articles[number] = article
            history.setdefault(number, []).append((amendment.uid, article))
            # Un article réécrit ou supprimé en entier ne se modifie plus.
            actions = actions_of(amendment, number)
            if any(isinstance(a, ReplaceLines) and not a.alineas for a in actions):
                closed.add(number)

    return Projection(articles, tuple(patches), initial, history)
