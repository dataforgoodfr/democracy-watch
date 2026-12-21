from fastapi import APIRouter, HTTPException

from ..core.database import Db, Fallback
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import Article

router = APIRouter(prefix="/articles", tags=["Articles"])


@router.get(
    "",
    summary="Lister les articles d'un dossier",
    description="`code_dossier` obligatoire, `code_texte` facultatif. Ordre de la navette, puis "
    "du document. Collection vide si le texte n'appartient pas au dossier.",
)
def list_articles(
    code_dossier: str,
    db: Db,
    fallback: Fallback,
    pagination: PaginationQuery,
    code_texte: str | None = None,
    shape: Shape = "full",
) -> Page[Article] | Page[str] | Count:
    return adapter.LISTING.respond(
        db, shape, pagination, fallback=fallback, code_dossier=code_dossier, code_texte=code_texte
    )


@router.get("/{code_article}", summary="Consulter un article")
def get_article(code_article: str, db: Db, fallback: Fallback) -> Article:
    item = adapter.LISTING.get(db, code_article, fallback)
    if item is None:
        raise HTTPException(404, "Article introuvable")
    return item
