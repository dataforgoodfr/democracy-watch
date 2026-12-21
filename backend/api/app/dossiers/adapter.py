"""Lecture des dossiers législatifs (vue v_dossiers)."""

from duckdb import DuckDBPyConnection

from ..core.database import FallbackOpener
from ..core.listing import Listing
from ..organes.adapter import ref as organe_ref
from .schemas import Dossier

VIEW = f"""
CREATE VIEW v_dossiers AS
SELECT
    d.id AS id, d.code_dossier AS code_dossier, d.titre AS title, d.titre_court AS short_title,
    d.procedure_dossier AS procedure_dossier,
    libelle_procedure(d.procedure_dossier) AS procedure_label, d.statut AS status,
    d.denouement AS outcome, d.date_depot AS submitted_on, d.date_denouement AS outcome_on,
    CASE WHEN d.denouement = 'promulgue' THEN {{
        'number': d.loi_numero, 'title': d.loi_titre, 'published_on': d.loi_date_jo,
        'legifrance_url': d.url_legifrance}} END AS loi,
    d.etape_code AS stage_code, d.etape_libelle AS stage_label,
    d.derniere_decision AS last_decision, d.date_dernier_acte AS last_act_on,
    d.date_prochain_acte AS next_act_on, {organe_ref("cf")} AS commission_fond
FROM dossiers d
LEFT JOIN organes cf ON cf.id = d.commission_fond_id
"""
LISTING = Listing("v_dossiers", "code_dossier", "submitted_on DESC NULLS LAST, id", Dossier)


def ref(alias: str) -> str:
    """STRUCT DossierRef d'un dossier joint sous `alias`."""
    return (
        f"CASE WHEN {alias}.id IS NOT NULL THEN {{'code_dossier': {alias}.code_dossier, "
        f"'title': {alias}.titre, 'short_title': {alias}.titre_court}} END"
    )


def get_dossier(
    db: DuckDBPyConnection, code_dossier: str, fallback: FallbackOpener | None = None
) -> Dossier | None:
    return LISTING.get(db, code_dossier, fallback)
