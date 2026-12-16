"""Formats d'entrée et de sortie de l'évaluation (#154).

Entrée : une étape du corpus (format de corpus.py, dont les noms de champs restent ceux des
données). Un algorithme en reçoit l'entrée et les amendements, et renvoie des CorpusArticle.
Sortie : une Row par article (les scores de chaque métrique), puis un SubsetSummary par
sous-ensemble d'articles. Les deux passent en JSON par dataclasses.asdict.
"""

from dataclasses import dataclass
from typing import NotRequired, TypedDict


class CorpusArticle(TypedDict):
    """Un article au format du corpus, officiel ou prédit."""

    # « PREMIER », « 5 BIS ». None dans une prédiction : article créé, dont le numéro n'est fixé
    # qu'à l'adoption ; il est alors apparié par son contenu (voir scoring.score_step).
    numero: str | None
    lignes: list[str]  # un alinéa par élément
    supprime: NotRequired[bool]


class Alinea(TypedDict):
    # Dans l'entrée d'un algorithme, le rang de l'alinéa à partir de 1. Dans sa sortie, l'alinéa
    # d'entrée dont il vient ; None : alinéa créé. Un alinéa réécrit en plusieurs garde l'id sur
    # le premier ; plusieurs réécrits en un, l'id du premier.
    id: int | None
    text: str


class TrackedArticle(TypedDict):
    """Un article tel que le lit et l'écrit un algorithme : chaque alinéa dit de quel alinéa
    d'entrée il vient. Le corpus et la sortie officielle n'ont pas d'id : voir tracked."""

    numero: str | None
    alineas: list[Alinea]
    supprime: NotRequired[bool]


def tracked(article: CorpusArticle) -> TrackedArticle:
    """L'article d'entrée d'un algorithme : chaque alinéa a pour id son rang. Un article supprimé
    garde ses alinéas : un amendement peut le rétablir."""
    alineas: list[Alinea] = [{"id": n, "text": t} for n, t in enumerate(article["lignes"], 1)]
    result: TrackedArticle = {"numero": article["numero"], "alineas": alineas}
    if "supprime" in article:
        result["supprime"] = article["supprime"]
    return result


def untracked(article: TrackedArticle) -> CorpusArticle:
    """L'article au format du corpus, pour le comparer à la sortie officielle."""
    lines = [alinea["text"] for alinea in article["alineas"]]
    result: CorpusArticle = {"numero": article["numero"], "lignes": lines}
    if "supprime" in article:
        result["supprime"] = article["supprime"]
    return result


class CorpusText(TypedDict):
    ref: str
    articles: list[CorpusArticle]


class Step(TypedDict):
    """Une étape du corpus, réduite à ce que lisent les métriques et les algorithmes."""

    id: str  # « <dossier>:<etape> »
    entree: CorpusText
    sortie: CorpusText
    amendements: list[dict]  # déposés sur l'entrée, champs de tricoteuses.Amendement sans l'auteur


class Stats(TypedDict):
    mean: float | None  # None : sous-ensemble vide
    median: float | None


@dataclass
class Row:
    """Résultat d'un article : les scores de chaque métrique, par nom de métrique."""

    id: str  # l'étape du corpus
    numero: str  # normalisé par text.number_key : « PREMIER » et « UNIQUE » deviennent « 1 »
    changed: bool  # la cible modifie l'article (texte, création ou suppression)
    scores: dict[str, dict[str, float]]


@dataclass
class SubsetSummary:
    """Résumé d'un sous-ensemble d'articles : leur nombre, et la moyenne et la médiane de chaque
    score."""

    articles: int
    scores: dict[str, dict[str, Stats]]
