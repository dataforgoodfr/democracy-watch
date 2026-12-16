"""regex_v0 : applique les amendements adoptés qui touchent un article entier.

Trois formules seulement, reconnues sans chercher de chaîne dans le texte :
- « Supprimer cet article. » : l'article est supprimé ;
- « Rédiger ainsi cet article : » ou « Rétablir cet article dans la rédaction suivante : » :
  les alinéas cités remplacent l'article ;
- amendement « APRÈS ART. … » ou « AVANT ART. … » : un article additionnel, dont le dispositif
  est le texte.

Les autres amendements sont ignorés : l'article reste tel qu'en entrée, comme pour identity.
"""

import html
import re

from projection.algorithms.base import Algorithm
from projection.eval.formats import Alinea, TrackedArticle
from projection.eval.metrics.text import number_key

DELETE = re.compile(r"^supprimer cet article\.?$", re.IGNORECASE)
REWRITE = re.compile(
    r"^(rédiger ainsi cet article|rétablir cet article dans la rédaction suivante)\s*:?$",
    re.IGNORECASE,
)
# Un dispositif d'article additionnel qui modifie en fait un amendement ou un alinéa du texte :
# ce n'est pas un nouvel article.
NOT_AN_ARTICLE = re.compile(r"substituer|cet amendement|l’alinéa\s*\d", re.IGNORECASE)
OPENING_QUOTE = re.compile(r"^«\s*")
CLOSING_QUOTE = re.compile(r"\s*»\s*\.?$")


def paragraphs(dispositif: str | None) -> list[str]:
    """Les alinéas du dispositif HTML : un par <p>, balises retirées, entités décodées et blancs
    réduits."""
    if not dispositif:
        return []
    parts = re.split(r"</p>|<br\s*/?>", dispositif)
    texts = (" ".join(html.unescape(re.sub(r"<[^>]+>", " ", p)).split()) for p in parts)
    return [t for t in texts if t]


def quoted_lines(lines: list[str]) -> list[str]:
    """Les alinéas cités par l'amendement, sans le guillemet ouvrant du premier ni le fermant du
    dernier : ce sont ceux de la citation, pas du texte cité."""
    if not lines:
        return []
    lines = [OPENING_QUOTE.sub("", lines[0]), *lines[1:]]
    lines[-1] = CLOSING_QUOTE.sub("", lines[-1])
    return [line for line in lines if line]


def rewritten(old: list[Alinea], lines: list[str]) -> list[Alinea]:
    """Les alinéas qui remplacent `old` : dans l'ordre, chacun prend l'id de l'alinéa remplacé de
    même rang ; ceux en plus sont créés."""
    ids = [a["id"] for a in old]
    return [{"id": ids[n] if n < len(ids) else None, "text": t} for n, t in enumerate(lines)]


def new_article(lines: list[str]) -> TrackedArticle:
    """Un article additionnel : numéro fixé à l'adoption, alinéas tous créés."""
    return {"numero": None, "alineas": [{"id": None, "text": line} for line in lines]}


def adopted(amendements: list[dict]) -> list[dict]:
    """Les amendements adoptés, sans les sous-amendements ni les doublons d'une série
    d'identiques, dans l'ordre d'examen."""
    kept, series = [], set()
    for a in sorted(amendements, key=lambda a: a.get("tri_amendement") or ""):
        if a.get("sort") != "Adopté" or a.get("parent_uid"):
            continue
        if serie := a.get("id_identique"):
            if serie in series:
                continue
            series.add(serie)
        kept.append(a)
    return kept


class RegexV0(Algorithm):
    """Applique les suppressions, réécritures complètes et articles additionnels adoptés."""

    name = "regex_v0"

    def predict(
        self, entree: list[TrackedArticle], amendements: list[dict]
    ) -> list[TrackedArticle]:
        articles: list[TrackedArticle] = [a.copy() for a in entree]
        by_number = {number_key(a["numero"]): a for a in articles if a["numero"]}
        created: dict[str, list[TrackedArticle]] = {}  # article voisin → articles additionnels

        for amendement in adopted(amendements):
            vise = " ".join((amendement.get("article_vise") or "").split())
            lines = paragraphs(amendement.get("dispositif"))
            if not lines:
                continue
            if vise.startswith(("APRÈS ART. ", "AVANT ART. ")):
                if not NOT_AN_ARTICLE.search(lines[0]):
                    neighbour = number_key(vise.split("ART. ", 1)[1])
                    created.setdefault(neighbour, []).append(new_article(lines))
                continue
            if not vise.startswith("ART. "):
                continue
            article = by_number.get(number_key(vise.removeprefix("ART. ")))
            if article is None:
                continue
            if DELETE.match(lines[0]) and len(lines) == 1:
                article["alineas"], article["supprime"] = [], True
            elif REWRITE.match(lines[0]) and len(lines) > 1:
                new = rewritten(article["alineas"], quoted_lines(lines[1:]))
                article["alineas"], article["supprime"] = new, False

        # Les articles additionnels suivent l'article qu'ils visent ; l'ordre ne compte pas pour
        # l'évaluation, qui les apparie par leur contenu.
        result: list[TrackedArticle] = []
        for article in articles:
            result.append(article)
            if article["numero"]:
                result.extend(created.pop(number_key(article["numero"]), []))
        for orphans in created.values():
            result.extend(orphans)
        return result
