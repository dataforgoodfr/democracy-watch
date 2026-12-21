from fastapi import APIRouter, HTTPException

from ..core.database import Db, Fallback
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import GroupePolitique

router = APIRouter(prefix="/groupes_politiques", tags=["Groupes politiques"])


@router.get(
    "",
    summary="Lister les groupes politiques",
    description="Avec `code_organe` : groupes dont au moins un membre siège dans cet organe "
    "(ex. l'Assemblée d'une législature, une commission). `current` : mandats en cours "
    "(par défaut) ou mandats dont les périodes se chevauchent.",
)
def list_groupes(
    db: Db,
    fallback: Fallback,
    pagination: PaginationQuery,
    code_organe: str | None = None,
    current: bool = True,
    shape: Shape = "full",
) -> Page[GroupePolitique] | Page[str] | Count:
    where, params = adapter.filters(code_organe, current=current)
    return adapter.LISTING.respond(
        db, shape, pagination, fallback=fallback, where=where, params=params
    )


@router.get("/{code_groupe}", summary="Consulter un groupe politique")
def get_groupe(code_groupe: str, db: Db, fallback: Fallback) -> GroupePolitique:
    item = adapter.LISTING.get(db, code_groupe, fallback)
    if item is None:
        raise HTTPException(404, "Groupe politique introuvable")
    return item
