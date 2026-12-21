from fastapi import APIRouter, HTTPException

from ..core.database import Db, Fallback
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import Amendement

router = APIRouter(prefix="/amendements", tags=["Amendements"])


@router.get(
    "",
    summary="Lister les amendements d'un texte",
    description="`code_dossier` et `code_texte` obligatoires, `code_article` facultatif. "
    "Collection vide si le texte n'appartient pas au dossier.",
)
def list_amendements(
    code_dossier: str,
    code_texte: str,
    db: Db,
    fallback: Fallback,
    pagination: PaginationQuery,
    code_article: str | None = None,
    shape: Shape = "full",
) -> Page[Amendement] | Page[str] | Count:
    return adapter.LISTING.respond(
        db,
        shape,
        pagination,
        fallback=fallback,
        code_dossier=code_dossier,
        code_texte=code_texte,
        code_article=code_article,
    )


@router.get("/{code_amendement}", summary="Consulter un amendement")
def get_amendement(code_amendement: str, db: Db, fallback: Fallback) -> Amendement:
    item = adapter.LISTING.get(db, code_amendement, fallback)
    if item is None:
        raise HTTPException(404, "Amendement introuvable")
    return item
