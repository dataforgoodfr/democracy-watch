"""Projections d'un texte : chaque amendement déposé, appliqué seul au texte par un algorithme.

Source : l'API Tricoteuses, par son adaptateur, en attendant que le lake ait des alinéas découpés
comme ceux de l'évaluation. Un alinéa est désigné par « <texte>:<article>:<rang> », le rang compté
à partir de 1 comme « al. 4 » : une version de texte ne change plus, l'identifiant est stable.

Les modifications sont calculées en comparant le texte à la prédiction, pour que tout algorithme
de projection/algorithms/ convienne. Un amendement sans modification est un amendement que
l'algorithme n'a pas su appliquer. Un sous-amendement est appliqué avec son parent, sans lequel il
ne vise rien, comme dans la visionneuse (projection/tools/viewer).

Limite : un article « (Non modifié) » arrive sans texte (tricoteuses.Article.inchange) ; les
amendements qui le visent n'y changent rien.
"""

import dataclasses
import re
import time
from difflib import SequenceMatcher
from functools import lru_cache
from typing import Literal

import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from projection.algorithms import PRODUCTION, Algorithm, all_algorithms
from projection.datasources import tricoteuses
from projection.eval.formats import CorpusArticle

router = APIRouter(prefix="/projections", tags=["Projections"])

AMENDMENTS_TTL = 600  # secondes : les sorts changent pendant l'examen du texte
_amendments: dict[str, tuple[float, list[tricoteuses.Amendement]]] = {}

# Mot à mot : « = » gardé, « - » retiré, « + » ajouté.
Segment = tuple[Literal["=", "-", "+"], str]


class Alinea(BaseModel):
    id: str
    text: str


class Article(BaseModel):
    number: str
    deleted: bool
    unchanged: bool  # « (Non modifié) » : texte absent, voir la limite du module
    alineas: list[Alinea]


class Change(BaseModel):
    """Un alinéa modifié, retiré ou ajouté par l'amendement."""

    article: str | None  # None : article créé
    alinea_id: str | None  # l'alinéa du texte ; None : alinéa ajouté
    inserted_after: str | None  # pour un alinéa ajouté ; None : en tête de l'article
    before: str | None
    after: str | None
    segments: list[Segment]


class Amendment(BaseModel):
    uid: str
    number: str
    article: str | None  # l'article visé, tel que l'écrit l'amendement : « ART. 12 »
    author: str | None  # « Bruno Garnier et 6 cosignataires », tel que le donne la source
    status: str | None
    parent_uid: str | None
    changes: list[Change]


class Projection(BaseModel):
    text_uid: str
    title: str
    algorithm: str
    articles: list[Article]
    amendments: list[Amendment]


@lru_cache(maxsize=64)
def read_text(uid: str) -> tricoteuses.Text:
    """Une version de texte ne change plus : gardée tant que le serveur tourne."""
    return tricoteuses.read_text(uid)


def read_amendments(uid: str) -> list[tricoteuses.Amendement]:
    now = time.monotonic()
    if (hit := _amendments.get(uid)) and now - hit[0] < AMENDMENTS_TTL:
        return hit[1]
    amendments = tricoteuses.text_amendements(uid)
    _amendments[uid] = (now, amendments)
    return amendments


def alinea_id(text_uid: str, number: str, rank: int) -> str:
    return f"{text_uid}:{'-'.join(number.split())}:{rank}"


def tokens(text: str | None) -> list[str]:
    """Les mots et signes, avec les espaces qui les précèdent."""
    return re.findall(r"\s*(?:\w+|[^\w\s])|\s+", text or "")


def segments(before: str | None, after: str | None) -> list[Segment]:
    old, new = tokens(before), tokens(after)
    result: list[Segment] = []
    for tag, i, j, k, m in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            result.append(("=", "".join(old[i:j])))
            continue
        if i < j:
            result.append(("-", "".join(old[i:j])))
        if k < m:
            result.append(("+", "".join(new[k:m])))
    return result


def line_changes(text_uid: str, number: str | None, old: list[str], new: list[str]) -> list[Change]:
    """Les alinéas qui diffèrent. Dans un bloc modifié, les alinéas sont appariés dans l'ordre ;
    ceux en trop sont retirés ou ajoutés après le dernier alinéa du bloc."""

    def ident(rank: int) -> str | None:
        return alinea_id(text_uid, number, rank) if number and rank else None

    changes = []
    for tag, i, j, k, m in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        for n in range(max(j - i, m - k)):
            before = old[i + n] if i + n < j else None
            after = new[k + n] if k + n < m else None
            changes.append(
                Change(
                    article=number,
                    alinea_id=ident(i + n + 1) if before is not None else None,
                    inserted_after=ident(j) if before is None else None,
                    before=before,
                    after=after,
                    segments=segments(before, after),
                )
            )
    return changes


def entree(text: tricoteuses.Text) -> list[CorpusArticle]:
    return [
        {"numero": a.numero, "lignes": list(a.lignes), "supprime": a.supprime}
        for a in text.articles
    ]


def preview(
    algorithm: Algorithm,
    text: tricoteuses.Text,
    amendment: tricoteuses.Amendement,
    parent: tricoteuses.Amendement | None,
) -> list[Change]:
    """Ce que changerait l'amendement s'il était adopté seul, avec son parent s'il en a un."""
    adopted = [{**dataclasses.asdict(a), "sort": "Adopté"} for a in (parent, amendment) if a]
    base = {a["numero"]: a for a in entree(text)}
    changes = []
    for article in algorithm.predict(entree(text), adopted):
        number = article["numero"]
        old = base.get(number)
        changes += line_changes(
            text.uid,
            number if old else None,
            [] if not old or old.get("supprime") else old["lignes"],
            [] if article.get("supprime") else article["lignes"],
        )
    return changes


class Algorithms(BaseModel):
    default: str
    names: list[str]


@router.get("/algorithms", response_model=Algorithms, summary="Lister les algorithmes")
def get_algorithms() -> Algorithms:
    return Algorithms(default=PRODUCTION, names=[a.name for a in all_algorithms()])


@router.get("", response_model=Projection, summary="Projeter chaque amendement d'un texte")
def get_projection(text_uid: str, algorithm: str = PRODUCTION) -> Projection:
    algorithms = {a.name: a for a in all_algorithms()}
    if algorithm not in algorithms:
        raise HTTPException(422, f"Unknown algorithm, expected one of: {', '.join(algorithms)}")
    try:
        text, amendments = read_text(text_uid), read_amendments(text_uid)
    except tricoteuses.TextNotFound as error:
        raise HTTPException(404, "Text not found") from error
    except requests.RequestException as error:
        raise HTTPException(502, "Tricoteuses is unavailable") from error

    by_uid = {a.uid: a for a in amendments}
    return Projection(
        text_uid=text.uid,
        title=text.titre,
        algorithm=algorithm,
        articles=[
            Article(
                number=a.numero,
                deleted=a.supprime,
                unchanged=a.inchange,
                alineas=[
                    Alinea(id=alinea_id(text.uid, a.numero, rank), text=line)
                    for rank, line in enumerate(a.lignes, 1)
                ],
            )
            for a in text.articles
        ],
        amendments=[
            Amendment(
                uid=a.uid,
                number=a.numero,
                article=a.article_vise,
                author=a.auteur,
                status=a.sort,
                parent_uid=a.parent_uid,
                changes=preview(algorithms[algorithm], text, a, by_uid.get(a.parent_uid or "")),
            )
            for a in amendments
        ],
    )
