"""Moteur de projection : rejoue les amendements adoptés sur les articles d'un texte.

Des chargés de plaidoyer lisent la sortie : on ne devine pas. Un amendement dont une seule
instruction n'est pas comprise ou ne s'applique pas est entièrement laissé de côté.

Ce module est l'adaptateur de l'évaluation : seul ici on connaît les champs des données.
Découpage des modules : docs/projection/05-architecture.md.

Limite : les sous-amendements ne sont pas appliqués. Un amendement sous-amendé qui ne modifie
que des mots est laissé de côté ; s'il ajoute, réécrit ou supprime des alinéas, ou crée un
article, il est appliqué dans sa rédaction d'origine, donc sans les sous-amendements adoptés.
"""

from projection.algorithms.base import Algorithm, Change, Preview
from projection.algorithms.engine.domain import Amendment, Article, Patch
from projection.algorithms.engine.reading import lines_of
from projection.algorithms.engine.usecases import preview, replay
from projection.eval.formats import CorpusArticle


def to_amendment(data: dict) -> Amendment:
    return Amendment(
        uid=data["uid"],
        label=" ".join((data["article_vise"] or "").upper().split()),
        lines=tuple(lines_of(data["dispositif"] or "") or ()),
        adopted=data["sort"] == "Adopté",
        parent_uid=data["parent_uid"],
        decided_at=data["date_sort"],
    )


def render(article: CorpusArticle, projected: Article | None) -> CorpusArticle:
    if projected is None:
        return article

    lines = [line.text for line in projected if line.text]
    if lines == article["lignes"]:
        return article

    return {"numero": article["numero"], "lignes": lines, "supprime": not lines}


def to_changes(patch: Patch) -> tuple[Change, ...]:
    """Les lignes du patch qui changent. Une ligne ajoutée suit le dernier alinéa d'origine vu
    avant elle : les lignes du patch sont dans l'ordre de l'article."""
    changes, last = [], 0
    for row in patch.rows:
        if row.alinea is not None:
            last = row.alinea
        if row.before != row.after:
            added = row.alinea is None and patch.article is not None
            changes.append(
                Change(patch.article, row.alinea, last if added else None, row.before, row.after)
            )
    return tuple(changes)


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

    def preview(
        self, entree: list[CorpusArticle], amendement: dict, parent: dict | None = None
    ) -> Preview:
        """Le patch du moteur : ses modifications, ou pourquoi il refuse. Un sous-amendement est
        refusé (sous_amendement) : le moteur ne sait pas encore l'appliquer seul."""
        texts = {a["numero"]: [] if a.get("supprime") else a["lignes"] for a in entree if a["numero"]}
        patch = preview(texts, to_amendment(amendement))
        return Preview(to_changes(patch), patch.reason, patch.instruction or None)
