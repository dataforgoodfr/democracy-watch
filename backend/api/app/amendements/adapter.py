"""Lecture des amendements (vue v_amendements)."""

from duckdb import DuckDBPyConnection

from ..articles.adapter import public_uid as article_public_uid
from ..articles.adapter import ref as article_ref
from ..core.listing import Listing
from ..dossiers.adapter import ref as dossier_ref
from ..groupes_politiques.adapter import ref as groupe_ref
from ..organes.adapter import ref as organe_ref
from ..personnes.adapter import ref as personne_ref
from ..textes.adapter import ref as texte_ref
from .schemas import Amendement

VIEW = f"""
CREATE VIEW v_amendements AS
SELECT
    a.code_amendement AS code_amendement, a.numero AS number,
    {dossier_ref("d")} AS dossier, {texte_ref("t")} AS texte,
    {article_ref("ar", "t")} AS article, a.article_vise AS targeted_article,
    a.alinea_numero AS paragraph_number, parent.code_amendement AS code_amendement_parent,
    {organe_ref("oe")} AS examining_organe, {personne_ref("au")} AS author,
    {organe_ref("ao")} AS author_organe, {groupe_ref("gpo", "gp")} AS groupe,
    a.statut AS status, a.denouement AS outcome, a.motif_denouement AS outcome_reason,
    a.date_depot AS submitted_on, a.date_denouement AS outcome_at,
    a.dispositif AS body, a.expose_sommaire AS explanation,
    a.id AS id, a.numero_ordre AS ordre_amendements, d.code_dossier AS code_dossier,
    t.code_texte AS code_texte, {article_public_uid("ar", "t")} AS code_article
FROM amendements a
    JOIN textes t ON t.id = a.texte_id
    JOIN dossiers d ON d.id = a.dossier_id
    LEFT JOIN articles ar ON ar.id = a.article_id
    LEFT JOIN amendements parent ON parent.id = a.parent_id
    LEFT JOIN organes oe ON oe.id = a.organe_examen_id
    LEFT JOIN personnes au ON au.id = a.auteur_id
    LEFT JOIN organes ao ON ao.id = a.auteur_organe_id
    LEFT JOIN groupes_politiques gp ON gp.organe_id = a.groupe_id
    LEFT JOIN organes gpo ON gpo.id = a.groupe_id
"""
LISTING = Listing(
    "v_amendements", "code_amendement", "ordre_amendements NULLS LAST, id", Amendement
)


def list_amendements(
    db: DuckDBPyConnection,
    *,
    code_dossier: str,
    code_texte: str,
    limit: int,
    offset: int,
    code_article: str | None = None,
) -> list[Amendement]:
    """Amendements d'un texte d'un dossier, éventuellement restreints à un article."""
    return LISTING.fetch(
        db,
        limit=limit,
        offset=offset,
        code_dossier=code_dossier,
        code_texte=code_texte,
        code_article=code_article,
    )
