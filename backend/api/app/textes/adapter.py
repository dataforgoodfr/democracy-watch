"""Lecture des textes (vue v_textes)."""

from duckdb import DuckDBPyConnection

from ..core.listing import Listing
from ..dossiers.adapter import ref as dossier_ref
from .schemas import Texte

VIEW = f"""
CREATE VIEW v_textes AS
SELECT
    t.code_texte AS code_texte, t.nature AS nature, t.numero AS number,
    {dossier_ref("d")} AS dossier,
    t.chambre AS chamber, pl.numero AS term, t.ordre_dossier AS ordre_textes, t.titre AS title,
    t.date_depot AS submitted_on, d.id AS dossier_id, d.code_dossier AS code_dossier
FROM textes t
JOIN dossiers d ON d.id = t.dossier_id
JOIN periodes_legislatives pl ON pl.id = t.periode_legislative_id
"""
LISTING = Listing("v_textes", "code_texte", "dossier_id, ordre_textes", Texte)


def ref(alias: str) -> str:
    """STRUCT TexteRef d'un texte joint sous `alias`."""
    return (
        f"CASE WHEN {alias}.id IS NOT NULL THEN {{'code_texte': {alias}.code_texte, "
        f"'nature': {alias}.nature, 'number': {alias}.numero}} END"
    )


def list_textes(
    db: DuckDBPyConnection, *, limit: int, offset: int, code_dossier: str | None = None
) -> list[Texte]:
    """Textes, dans l'ordre de la navette de chaque dossier."""
    return LISTING.fetch(db, limit=limit, offset=offset, code_dossier=code_dossier)
