"""Lecture des organes (vue v_organes)."""

from duckdb import DuckDBPyConnection

from ..core.database import fetch_all
from ..core.listing import Listing
from .schemas import Organe, TypeOrgane

ORGANE_COLUMNS = """
    o.code_organe AS code_organe, o.organe_type AS organe_type, o.nom AS name,
    o.nom_court AS short_name,
    libelle_type_organe(o.organe_type) AS type_label, famille_du_type(o.organe_type) AS family,
    o.chambre AS chamber, parent.code_organe AS code_organe_parent,
    o.date_debut AS start_date, o.date_fin AS end_date, o.id AS id,
    o.organe_type::VARCHAR::type_organe AS sort_type, o.chambre::VARCHAR::chambre AS sort_chamber
"""
ORGANE_FROM = "organes o LEFT JOIN organes parent ON parent.id = o.parent_id"
VIEW = f"CREATE VIEW v_organes AS SELECT {ORGANE_COLUMNS} FROM {ORGANE_FROM}"
LISTING = Listing("v_organes", "code_organe", "sort_type, name, id", Organe, long=True)


def ref(alias: str) -> str:
    """STRUCT OrganeRef d'un organe joint sous `alias` ; NULL sans organe."""
    return (
        f"CASE WHEN {alias}.id IS NOT NULL THEN {{'code_organe': {alias}.code_organe, "
        f"'organe_type': {alias}.organe_type, "
        f"'name': {alias}.nom, 'short_name': {alias}.nom_court}} END"
    )


def list_types(db: DuckDBPyConnection) -> list[TypeOrgane]:
    rows = fetch_all(
        db,
        """
        SELECT code, libelle_type_organe(code) AS label, famille_du_type(code) AS family,
               chambre_du_type(code) AS chamber
        FROM (SELECT unnest(enum_range(NULL::type_organe))::VARCHAR AS code)
        """,
    )
    return [TypeOrgane.model_validate(row) for row in rows]


def concurrent_mandates(a: str, b: str, *, current: bool) -> str:
    """Deux mandats `a` et `b` tous deux en cours, ou dont les périodes se chevauchent."""
    if current:
        return f"{a}.date_fin IS NULL AND {b}.date_fin IS NULL"
    return f"se_chevauchent({a}.date_debut, {a}.date_fin, {b}.date_debut, {b}.date_fin)"
