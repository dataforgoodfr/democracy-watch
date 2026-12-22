"""Les cas d'usage : prévisualiser un amendement, rejouer les votes."""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from operator import attrgetter

from projection.algorithms.engine.actions import DeleteArticle, RewriteArticle, WordAction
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
from projection.algorithms.engine.reading import is_instruction, read_all


@dataclass(frozen=True)
class Projection:
    """Le résultat des votes."""

    articles: dict[str, Article]
    patches: tuple[Patch, ...]
    initial: dict[str, Article]
    history: dict[str, list[tuple[str, Article]]]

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
        if not lines or is_instruction(lines):
            return replace(patch, reason=Reason.NOT_UNDERSTOOD), None
        return replace(patch, rows=tuple(Row(None, None, line) for line in lines)), None

    # Un article supprimé reste connu, vide : il peut être rétabli.
    if (base := articles.get(number or "")) is None:
        return replace(patch, reason=Reason.UNKNOWN_ARTICLE), None

    if not lines:
        return replace(patch, reason=Reason.NOT_UNDERSTOOD), None

    article = base
    for unit, action in read_all(lines, number or ""):
        try:
            if action is None:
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
    return [action for _, action in read_all(amendment.lines, number)]


def first_of_each_vote(amendments: Iterable[Amendment]) -> list[Amendment]:
    """Le premier amendement de chaque vote, dans l'ordre du vote ; les autres sont écartés."""
    firsts: dict[tuple, Amendment] = {}
    for amendment in sorted(amendments, key=attrgetter("chronology")):
        firsts.setdefault(amendment.vote, amendment)

    return list(firsts.values())


def fold(amendment: Amendment, children: Sequence[Amendment]) -> Amendment | None:
    """L'amendement tel que ses sous-amendements l'ont modifié ; None si un seul résiste.

    Un sous-amendement de mots se lit comme sur un article dont les alinéas seraient les lignes
    du dispositif de son parent.
    """
    number = article_number(amendment.label) or ""
    readings = [actions_of(child, number) for child in children]
    if not all(readings) or not all(isinstance(a, WordAction) for r in readings for a in r):
        return None

    dispositif = article_of(amendment.lines)
    try:
        for action in (action for reading in readings for action in reading):
            dispositif = action.apply(dispositif)
    except Refusal:
        return None

    folded = replace(amendment, lines=tuple(line.text for line in dispositif if line.text))

    return None if number and None in actions_of(folded, number) else folded


def replay(texts: Mapping[str, Sequence[str]], amendments: Iterable[Amendment]) -> Projection:
    """Applique les amendements adoptés dans l'ordre du vote, chacun modifié d'abord par ses
    sous-amendements."""
    initial = {number: article_of(lines) for number, lines in texts.items()}
    articles = dict(initial)
    history: dict[str, list[tuple[str, Article]]] = {}

    adopted = [a for a in amendments if a.adopted]
    parents = {a.uid: a for a in adopted if not a.parent_uid}
    subamendments: dict[tuple, list[Amendment]] = {}
    for child in filter(attrgetter("parent_uid"), adopted):
        if parent := parents.get(child.parent_uid or ""):
            subamendments.setdefault(parent.vote, []).append(child)

    closed: set[str] = set()
    patches = []

    for amendment in first_of_each_vote(parents.values()):
        children = first_of_each_vote(subamendments.get(amendment.vote, []))
        folded = fold(amendment, children) if children else None
        voted = folded or amendment
        unresolved = bool(children) and folded is None
        number = article_number(amendment.label)
        article = None

        if number in closed:
            patch = Patch(amendment.uid, number, reason=Reason.TARGET_GONE)
        # Sous-amendés sans qu'on sache comment, des mots ne sont plus ceux qui ont été votés.
        elif (
            unresolved
            and number in articles
            and all(isinstance(a, WordAction) for a in actions_of(amendment, number))
        ):
            patch = Patch(amendment.uid, number, reason=Reason.SUBAMENDED)
        else:
            patch, article = attempt(articles, voted)

        applied = tuple(child.uid for child in children) if folded else ()
        patches.append(replace(patch, subamended=unresolved, subamendments=applied))

        if number and article is not None:
            articles[number] = article
            history.setdefault(number, []).append((amendment.uid, article))
            actions = actions_of(voted, number)
            if any(isinstance(a, (RewriteArticle, DeleteArticle)) for a in actions):
                closed.add(number)

    return Projection(articles, tuple(patches), initial, history)
