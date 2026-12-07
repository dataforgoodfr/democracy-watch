"""Moteur de projection : rejoue les amendements adoptés sur les articles d'un texte.

Des chargés de plaidoyer lisent la sortie : on ne devine pas. Un amendement dont une seule
instruction n'est pas comprise ou ne s'applique pas est entièrement laissé de côté.

Ce module est l'adaptateur de l'évaluation : seul ici on connaît les champs des données.
Découpage des modules : docs/projection/05-architecture.md.

Limite : les sous-amendements ne sont pas appliqués. Un amendement sous-amendé qui ne modifie
que des mots est laissé de côté ; s'il ajoute, réécrit ou supprime des alinéas, ou crée un
article, il est appliqué dans sa rédaction d'origine, donc sans les sous-amendements adoptés.
"""

from projection.algorithms.base import Algorithm
from projection.algorithms.engine.domain import Amendment, Article
from projection.algorithms.engine.reading import lines_of
from projection.algorithms.engine.usecases import replay
from projection.eval.formats import CorpusArticle


def to_amendment(data: dict) -> Amendment:
    """Un amendement des données, au format du moteur."""
    return Amendment(
        uid=data["uid"],
        label=" ".join((data["article_vise"] or "").upper().split()),
        lines=tuple(lines_of(data["dispositif"] or "") or ()),
        adopted=data["sort"] == "Adopté",
        parent_uid=data["parent_uid"],
        decided_at=data["date_sort"],
    )


def render(article: CorpusArticle, projected: Article | None) -> CorpusArticle:
    """L'article projeté, ou l'article d'origine s'il n'a pas changé."""
    if projected is None:
        return article
    lines = [line.text for line in projected if line.text]
    if lines == article["lignes"]:
        return article
    return {"numero": article["numero"], "lignes": lines, "supprime": not lines}


class Engine(Algorithm):
    """Applique les amendements adoptés, dans l'ordre de leur sort."""

    name = "engine"

    def predict(self, entree: list[CorpusArticle], amendements: list[dict]) -> list[CorpusArticle]:
        texts = {a["numero"]: a["lignes"] for a in entree if a["numero"]}
        projection = replay(texts, map(to_amendment, amendements))
        created: list[CorpusArticle] = [
            {"numero": None, "lignes": [r.after for r in p.rows if r.after], "supprime": False}
            for p in projection.patches
            if p.article is None and p.rows
        ]
        return [render(a, projection.articles.get(a["numero"] or "")) for a in entree] + created
