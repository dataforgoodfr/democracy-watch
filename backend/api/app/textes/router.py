from fastapi import APIRouter, HTTPException

from ..core.database import Db
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import Texte

router = APIRouter(prefix="/textes", tags=["Textes"])


@router.get(
    "",
    summary="Lister les textes",
    description="`code_dossier` facultatif. Ordre de la navette dans chaque dossier.",
)
def list_textes(
    db: Db,
    pagination: PaginationQuery,
    code_dossier: str | None = None,
    shape: Shape = "full",
) -> Page[Texte] | Page[str] | Count:
    return adapter.LISTING.respond(db, shape, pagination, code_dossier=code_dossier)


@router.get("/{code_texte}", summary="Consulter un texte")
def get_texte(code_texte: str, db: Db) -> Texte:
    item = adapter.LISTING.get(db, code_texte)
    if item is None:
        raise HTTPException(404, "Texte introuvable")
    return item
