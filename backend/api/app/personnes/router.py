from fastapi import APIRouter, HTTPException

from ..core.database import Db, Fallback
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import Personne

router = APIRouter(prefix="/personnes", tags=["Personnes"])


@router.get(
    "",
    summary="Lister les membres d'un organe",
    description="`code_organe` obligatoire (ex. l'Assemblée d'une législature, une commission) ; "
    "`code_groupe` facultatif restreint aux membres de ce groupe. `current` : mandats en cours "
    "(par défaut) ou mandats dont les périodes se chevauchent.",
)
def list_personnes(
    code_organe: str,
    db: Db,
    fallback: Fallback,
    pagination: PaginationQuery,
    code_groupe: str | None = None,
    current: bool = True,
    shape: Shape = "full",
) -> Page[Personne] | Page[str] | Count:
    where, params = adapter.filters(code_organe, code_groupe, current=current)
    return adapter.LISTING.respond(
        db, shape, pagination, fallback=fallback, where=where, params=params
    )


@router.get(
    "/{code_personne}",
    summary="Consulter une personne",
    description="`code_personne` : slug de la personne.",
)
def get_personne(code_personne: str, db: Db, fallback: Fallback) -> Personne:
    item = adapter.LISTING.get(db, code_personne, fallback)
    if item is None:
        raise HTTPException(404, "Personne introuvable")
    return item
