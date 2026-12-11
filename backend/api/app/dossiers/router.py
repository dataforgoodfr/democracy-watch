from fastapi import APIRouter, HTTPException

from ..core.database import Db
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import Dossier

router = APIRouter(prefix="/dossiers", tags=["Dossiers"])


@router.get(
    "",
    summary="Lister les dossiers législatifs",
    description="Sommet de la hiérarchie législative. Du dépôt le plus récent au plus ancien.",
)
def list_dossiers(
    db: Db, pagination: PaginationQuery, shape: Shape = "full"
) -> Page[Dossier] | Page[str] | Count:
    return adapter.LISTING.respond(db, shape, pagination)


@router.get("/{code_dossier}", summary="Consulter un dossier législatif")
def get_dossier(code_dossier: str, db: Db) -> Dossier:
    item = adapter.get_dossier(db, code_dossier)
    if item is None:
        raise HTTPException(404, "Dossier législatif introuvable")
    return item
