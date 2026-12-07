"""Projette les amendements d'une étape sur son texte.

Contrat de l'appelant : `text` est le texte OFFICIEL d'entrée de l'étape et `amendments` les
amendements à appliquer (le moteur ne filtre pas sur le sort).

Chaque amendement est lu seul (`draft`), exact ou absent. Les identiques sont fusionnés, les
conflits d'un même article réglés (`merge`), puis les amendements restants rejoués dans l'ordre
(`replay`). Fonction pure : mêmes entrées, même sortie, aucun I/O.
"""

import dataclasses
from collections.abc import Iterable

from engine.domain import identity
from engine.domain.documents import Amendment, Text
from engine.domain.grafting import graft
from engine.domain.patch import apply, deletes_article
from engine.domain.refusal import Refusal
from engine.domain.trace import Projection, Result, StepProjection
from engine.domain.tree import ArticleTree, Origin, paragraph_of
from engine.usecases.draft import Draft, draft
from engine.usecases.merge import resolve_conflicts
from engine.usecases.replay import replay


def _created(item: Draft) -> Result:
    """Le nouvel article d'un amendement, dont chaque mot a cet amendement pour origine."""
    origin = Origin(item.text_uid, item.origin)
    paragraphs = tuple(
        paragraph_of(identity.written_paragraph_id(item.origin, rank), line, origin)
        for rank, line in enumerate(item.body, start=1)
    )
    return Result(None, item.body, paragraphs=paragraphs)


def _decide(item: Draft) -> Projection:
    """L'issue d'un brouillon dont les conflits sont réglés : appliqué, ou refusé."""
    refused = item.refusal or next((i for i in item.instructions if i.reason is not None), None)
    reason, detail = (refused.reason, refused.detail) if refused else (None, "")
    result = None
    if reason is None and item.creates:
        result = _created(item)
    elif reason is None and item.article is not None and item.tree is not None:
        result = Result(
            item.article.number,
            apply(item.article.lines, item.patch),
            deletes_article(item.patch),
            graft(item.tree, item.patch, item.text_uid).paragraphs,
        )
    return Projection(item.amendment.number, item.number, result, reason, detail, item.instructions)


def _twins(drafts: list[Draft]) -> dict[int, int]:
    """Pour chaque amendement identique à un précédent : l'indice du premier, qui le représente.

    Identiques : même série (`twin_group`), même article, même dispositif.
    """
    first_of: dict[tuple[str, str | None, tuple[str, ...]], int] = {}
    represented_by: dict[int, int] = {}
    for index, item in enumerate(drafts):
        group = item.amendment.twin_group
        if item.refusal is None and group is not None:
            first = first_of.setdefault((group, item.number, item.body), index)
            if first != index:
                represented_by[index] = first
    return represented_by


def _by_article(drafts: list[Draft], twins: dict[int, int]) -> dict[str, list[int]]:
    """Indices des brouillons applicables et non représentés, par numéro d'article."""
    groups: dict[str, list[int]] = {}
    for index, item in enumerate(drafts):
        if item.number is not None and index not in twins and item.applicable:
            groups.setdefault(item.number, []).append(index)
    return groups


def _article_result(tree: ArticleTree) -> Result:
    """Texte projeté d'un article. Sans alinéa : article supprimé."""
    return Result(tree.number, tree.lines, not tree.paragraphs, tree.paragraphs)


def project(text: Text, amendments: Iterable[Amendment]) -> StepProjection:
    """Projette `amendments` sur `text` : l'issue de chacun, et les articles modifiés ou créés."""
    drafts = [draft(text, amendment) for amendment in amendments]
    twins = _twins(drafts)
    trees: dict[str, ArticleTree] = {}  # articles modifiés
    for number, indices in _by_article(drafts, twins).items():
        merged = resolve_conflicts([drafts[i] for i in indices])
        reference = merged[0].tree
        assert reference is not None
        current = reference
        for index, item in zip(indices, merged, strict=True):
            drafts[index] = item
            if not item.applicable:
                continue
            try:
                current = trees[number] = replay(current, reference, item)
            except Refusal as refusal:
                drafts[index] = item.refused(refusal)

    projections: list[Projection] = []
    for index, item in enumerate(drafts):
        if index in twins:  # le représentant est avant : sa projection existe déjà
            represented = projections[twins[index]]
            projections.append(dataclasses.replace(represented, amendment=item.amendment.number))
        else:
            projections.append(_decide(item))

    modified = [_article_result(trees[a.number]) for a in text.articles if a.number in trees]
    # Deux amendements au texte identique ne créent qu'un article.
    created = {p.result.lines: p.result for p in projections if p.result and p.article is None}
    return StepProjection(tuple(projections), (*modified, *created.values()))
