"""Moteur de projection : rejoue les amendements adoptés sur les articles d'un texte.

Ce module est l'adaptateur de l'évaluation : seul ici on connaît les champs et le HTML des données.
Documentation : docs/projection/README.md.
"""

import html
import re
from functools import cache

from projection.algorithms.base import Algorithm
from projection.algorithms.engine.domain import Amendment, Article
from projection.algorithms.engine.usecases import replay
from projection.eval.formats import CorpusArticle

TABLE = re.compile(r"(?is)<table\b.*?</table>")
END_OF_PARAGRAPH = re.compile(r"(?i)</p>")
BLOCK_END = re.compile(r"(?i)</(?:p|tr|li|div)>")
LINE_BREAK = re.compile(r"(?i)<br\s*/?>|</t[dh]>")
TAG = re.compile(r"<[^>]*>")
ENTITY = re.compile(r"&(?:#[0-9]+;?|#[xX][0-9a-fA-F]+;?|[^\t\n\f <&#;]{1,32};?)")


@cache
def resolve(entity: str) -> str:
    return html.unescape(entity)


def unescape(text: str) -> str:
    return ENTITY.sub(lambda match: resolve(match[0]), text) if "&" in text else text


def lines_of(markup: str) -> list[str]:
    """Une ligne de texte par paragraphe ou par ligne de tableau ; les cellules d'une ligne, leurs
    paragraphes et les retours à la ligne (<br>) sont séparés d'une espace."""
    if "<table" in markup.lower():
        markup = TABLE.sub(lambda m: END_OF_PARAGRAPH.sub(" ", m[0]), markup)

    lines = []
    for block in BLOCK_END.split(markup):
        text = LINE_BREAK.sub(" ", block)
        lines.append(" ".join(unescape(TAG.sub("", text)).split()))

    return [line for line in lines if line]


def to_amendment(data: dict) -> Amendment:
    return Amendment(
        uid=data["uid"],
        label=" ".join((data["article_vise"] or "").upper().split()),
        lines=tuple(lines_of(data["dispositif"] or "")),
        adopted=data["sort"] == "Adopté",
        parent_uid=data["parent_uid"],
        decided_at=data["date_sort"],
        discussion_rank=data["tri_amendement"],
        series=data["id_identique"],
    )


def render(article: CorpusArticle, projected: Article | None) -> CorpusArticle:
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
        adopted = (to_amendment(a) for a in amendements if a["sort"] == "Adopté")
        projection = replay(texts, adopted)

        created: list[CorpusArticle] = [
            {"numero": None, "lignes": [r.after for r in p.rows if r.after], "supprime": False}
            for p in projection.patches
            if p.article is None and p.rows
        ]

        return [render(a, projection.articles.get(a["numero"] or "")) for a in entree] + created
