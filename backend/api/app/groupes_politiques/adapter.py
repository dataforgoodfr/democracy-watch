"""Lecture des groupes politiques, sous-type d'organes (vue v_groupes_politiques)."""

from ..core.listing import Listing
from ..organes.adapter import ORGANE_COLUMNS, ORGANE_FROM, concurrent_mandates
from .schemas import GroupePolitique

COLUMNS = f"""{ORGANE_COLUMNS},
    gp.couleur AS color, gp.logo_url AS logo_url, gp.position_politique AS political_position
"""
VIEW = f"""
CREATE VIEW v_groupes_politiques AS
SELECT {COLUMNS} FROM {ORGANE_FROM} JOIN groupes_politiques gp ON gp.organe_id = o.id
"""
LISTING = Listing(
    "v_groupes_politiques", "code_organe", "sort_chamber, name, id", GroupePolitique, long=True
)


def ref(organe: str, groupe: str) -> str:
    """STRUCT GroupePolitiqueRef des alias `organe` et `groupe` ; NULL sans groupe."""
    return (
        f"CASE WHEN {groupe}.organe_id IS NOT NULL THEN {{'code_organe': {organe}.code_organe, "
        f"'name': {organe}.nom, 'short_name': {organe}.nom_court, 'color': {groupe}.couleur}} END"
    )


def current_ref(personne_id: str) -> str:
    """Sous-requête : groupe du mandat de groupe en cours le plus récent de la personne."""
    return f"""(
        SELECT arg_max({ref("cgo", "cgp")}, cg.date_debut)
        FROM mandats cg
        JOIN groupes_politiques cgp ON cgp.organe_id = cg.organe_id
        JOIN organes cgo ON cgo.id = cg.organe_id
        WHERE cg.personne_id = {personne_id} AND cg.date_fin IS NULL
    )"""


def filters(code_organe: str | None, *, current: bool) -> tuple[list[str], dict[str, str]]:
    """Groupes dont un membre siège dans l'organe `code_organe`."""
    if code_organe is None:
        return [], {}
    condition = f"""EXISTS (
        SELECT 1 FROM mandats g
        JOIN mandats m ON m.personne_id = g.personne_id
        JOIN organes mo ON mo.id = m.organe_id
        WHERE g.organe_id = v_groupes_politiques.id AND mo.code_organe = $code_organe
          AND {concurrent_mandates("m", "g", current=current)})"""
    return [condition], {"code_organe": code_organe}
