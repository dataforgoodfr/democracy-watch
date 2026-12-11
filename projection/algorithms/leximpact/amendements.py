"""Comprendre les amendements : lesquels appliquer, dans quel ordre, et quel article ils visent.

leximpact applique un amendement isolé : il ne connaît ni le sort des amendements, ni leur ordre
d'examen. Ce module s'en charge. Les sous-amendements sont écartés (voir README, « Ajouter les
sous-amendements »). Les champs lus sont ceux de tricoteuses.Amendement (sort, parent_uid,
id_identique, tri_amendement…).
"""

import enum
import re
from typing import NamedTuple

from projection.eval.metrics.text import number_key

ADOPTED = "Adopté"
# Clé de tri des amendements sans ordre d'examen : « ~ » vient après toutes les lettres, ils sont
# donc rangés à la fin.
NO_EXAMINATION_ORDER = "~"
# « ART. 5 BIS », « APRÈS ART. PREMIER », « AVANT ART. 3 » ; « TITRE » ne vise pas d'article.
# Groupe 1 : AVANT ou APRÈS, facultatif ; groupe 2 : le libellé de l'article.
ARTICLE_VISE = re.compile(r"^\s*(?:(AVANT|APR[ÈE]S)\s+)?(ART\.?\s*\S.*?)\s*$", re.I)


# --- Choisir les amendements à appliquer ----------------------------------------------------


def get_examination_sort_key(amendement: dict) -> tuple[str, int]:
    """La clé de tri dans l'ordre d'examen : tri_amendement, puis numero_ordre pour départager.
    Les amendements sans ordre d'examen sont rangés à la fin."""
    tri_amendement = amendement.get("tri_amendement")
    if not tri_amendement:
        tri_amendement = NO_EXAMINATION_ORDER
    numero_ordre = amendement.get("numero_ordre")
    if numero_ordre is None:
        numero_ordre = 0
    return (tri_amendement, numero_ordre)


def is_subamendment(amendement: dict) -> bool:
    """Vrai pour un sous-amendement : il modifie le dispositif de son parent, pas le texte."""
    return bool(amendement.get("parent_uid"))


def select_amendements_to_apply(amendements: list[dict]) -> list[dict]:
    """Les amendements à appliquer au texte, dans l'ordre d'examen : les adoptés, et pour une
    série d'identiques le premier examiné. Les sous-amendements sont écartés : ils ne sont pas
    appliqués (leximpact ne les gère pas), leur parent garde sa rédaction d'origine."""
    selected = []
    seen_series = set()
    for amendement in sorted(amendements, key=get_examination_sort_key):
        if amendement["sort"] != ADOPTED:
            continue
        if is_subamendment(amendement):
            continue
        # Des amendements identiques sont votés ensemble : le texte n'est modifié qu'une fois.
        serie = amendement.get("id_identique")
        if serie is not None:
            if serie in seen_series:
                continue
            seen_series.add(serie)
        selected.append(amendement)
    return selected


# --- Lire l'article visé --------------------------------------------------------------------


class TargetPosition(enum.StrEnum):
    """Où agit l'amendement par rapport à l'article visé. Les valeurs sont celles qu'attend
    leximpact (targetPosition) : elles lui sont envoyées telles quelles."""

    ON_ARTICLE = "on_article"  # « ART. 3 » : modifie l'article
    BEFORE_ARTICLE = "before_article"  # « AVANT ART. 3 » : crée un article avant
    AFTER_ARTICLE = "after_article"  # « APRÈS ART. 3 » : crée un article après


class TargetedArticle(NamedTuple):
    """L'article visé par un amendement, lu dans son champ article_vise."""

    position: TargetPosition
    label: str  # « ART. PREMIER » : le libellé envoyé à leximpact
    normalized_number: str  # « 1 » : pour retrouver l'article dans le texte (number_key)


def parse_targeted_article(article_vise: str | None) -> TargetedArticle | None:
    """L'article visé, ou None si l'amendement ne vise pas un article (« TITRE », rien).
    « APRÈS ART. PREMIER » → TargetedArticle(AFTER_ARTICLE, « ART. PREMIER », « 1 »)."""
    if article_vise is None:
        return None
    match = ARTICLE_VISE.match(article_vise)
    if match is None:
        return None
    side = match[1]
    if side is None:
        position = TargetPosition.ON_ARTICLE
    elif side.upper() == "AVANT":
        position = TargetPosition.BEFORE_ARTICLE
    else:  # APRÈS ou APRES
        position = TargetPosition.AFTER_ARTICLE
    label = match[2]
    number = re.sub(r"^ART\.?\s*", "", label, flags=re.I)
    return TargetedArticle(position, label, number_key(number))
