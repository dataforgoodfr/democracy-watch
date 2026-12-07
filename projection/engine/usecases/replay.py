"""Rejeu : appliquer un amendement sur l'état courant de son article.

L'ordre des amendements est celui que fournit l'appelant : ce module n'ordonne rien.

Un patch n'a de sens que contre sa base : on ne décale jamais ses positions. L'amendement est
relu contre l'état courant. Le numéro d'alinéa se lit dans l'article d'origine et se
retrouve par identifiant ; les mots cités se cherchent dans l'alinéa tel qu'il est maintenant.
Ce qui était là dans la référence et n'y est plus (alinéa réécrit, mots retirés par un amendement
adopté plus tôt) est `TARGET_GONE` : l'amendement est tombé, il n'est pas appliqué à côté.
Une insertion fait exception : elle ne dépend que de l'endroit de l'alinéa visé, pas de son texte
(voir `remap_insertion`).
"""

import dataclasses
import itertools

from engine.actions.paragraphs import InsertNode
from engine.domain.documents import Article
from engine.domain.grafting import graft
from engine.domain.operation import Operation
from engine.domain.patch import Patch, apply, conflicts, deletes_article
from engine.domain.refusal import Reason, Refusal
from engine.domain.target import remap, remap_insertion
from engine.domain.tolerance import Tolerance, loosest
from engine.domain.tree import ArticleTree
from engine.usecases.draft import Draft


def _plan(moved: Operation, current: Article) -> Patch:
    """Patch de `moved` contre l'état courant ; une citation absente est « disparue ».

    L'amendement a été lu sans refus sur le texte d'entrée : si ses mots cités ne sont plus dans
    l'alinéa, c'est qu'un amendement adopté plus tôt les a retirés ou réécrits.
    """
    try:
        return moved.plan(current)
    except Refusal as refusal:
        if refusal.reason is Reason.QUOTE_MISSING:
            raise Refusal(Reason.TARGET_GONE, refusal.detail) from None
        raise


def _check_tolerance(patch: Patch, allowed: Tolerance | None) -> None:
    """Refuse un palier de tolérance plus lâche que celui du dépôt.

    Si les mots cités n'étaient exacts (ou tolérés) qu'au dépôt, un écart apparu depuis vient d'un
    amendement adopté plus tôt, pas d'une coquille : la cible a disparu.
    """
    used = loosest(splice.tolerance for splice in patch)
    order = list(Tolerance)
    if used is not None and (allowed is None or order.index(used) > order.index(allowed)):
        raise Refusal(Reason.TARGET_GONE, f"mots cités retrouvés seulement par tolérance ({used})")


def replay(current: ArticleTree, reference: ArticleTree, draft: Draft) -> ArticleTree:
    """L'article après `draft` ; `Refusal` si l'amendement ne s'y applique plus.

    `draft` est applicable. `reference` : l'article d'origine, où sont lus les numéros d'alinéa.
    Tout ou rien : une instruction refusée refuse tout l'amendement.
    """
    view = Article(current.number, current.lines)
    patches = []
    for instruction in draft.instructions:
        operation = instruction.operation
        assert operation is not None
        if isinstance(operation, InsertNode):
            target, after = remap_insertion(operation.target, reference, current, operation.after)
            moved = dataclasses.replace(operation, target=target, after=after)
        else:
            moved = operation.with_target(remap(operation.target, reference, current))
        patch = _plan(moved, view)
        _check_tolerance(patch, instruction.tolerance)
        patches.append(tuple(dataclasses.replace(s, origin=draft.origin) for s in patch))
    for a, b in itertools.combinations(patches, 2):
        if any(conflicts(x, y) for x in a for y in b):
            raise Refusal(Reason.CONFLICT, "instructions non disjointes")
    patch = tuple(splice for part in patches for splice in part)
    if patch and not apply(view.lines, patch) and not deletes_article(patch):
        raise Refusal(Reason.OUT_OF_SCOPE, "tous les alinéas supprimés : supprimer l'article")
    return graft(current, patch, draft.text_uid)
