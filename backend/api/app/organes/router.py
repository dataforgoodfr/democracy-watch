from fastapi import APIRouter, HTTPException

from ..core.database import Db
from ..core.listing import Shape
from ..schemas import Count, Page, PaginationQuery
from . import adapter
from .schemas import Organe, TypeOrgane

router = APIRouter(prefix="/organes", tags=["Organes"])


# Déclarée avant /{code_organe} : « types » n'est pas un code d'organe.
@router.get("/types", summary="Lister les types d'organes")
def list_types(db: Db) -> list[TypeOrgane]:
    return adapter.list_types(db)


@router.get(
    "",
    summary="Lister les organes",
    description="Sommet de la hiérarchie des acteurs. Filtre facultatif par type "
    "(code de `/organes/types`, ex. `COMPER`).",
)
def list_organes(
    db: Db, pagination: PaginationQuery, type: str | None = None, shape: Shape = "full"
) -> Page[Organe] | Page[str] | Count:
    where, params = ([], {}) if type is None else (["organe_type::VARCHAR = $type"], {"type": type})
    return adapter.LISTING.respond(db, shape, pagination, where=where, params=params)


@router.get("/{code_organe}", summary="Consulter un organe")
def get_organe(code_organe: str, db: Db) -> Organe:
    item = adapter.LISTING.get(db, code_organe)
    if item is None:
        raise HTTPException(404, "Organe introuvable")
    return item
