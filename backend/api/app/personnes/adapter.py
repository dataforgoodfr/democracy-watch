"""Lecture des personnes (vue v_personnes, mandats)."""

from ..core.listing import Listing
from ..groupes_politiques.adapter import current_ref
from ..organes.adapter import concurrent_mandates
from .schemas import Personne

COLUMNS = f"""
    p.slug AS code_personne, p.prenom AS first_name, p.nom AS last_name, p.civilite AS civility,
    p.profession AS profession, p.photo_url AS photo_url, {current_ref("p.id")} AS groupe,
    p.id AS id
"""
VIEW = f"CREATE VIEW v_personnes AS SELECT {COLUMNS} FROM personnes p"
LISTING = Listing("v_personnes", "code_personne", "last_name, first_name, id", Personne)


def ref(alias: str) -> str:
    """STRUCT PersonneRef d'une personne jointe sous `alias` ; NULL sans personne."""
    return (
        f"CASE WHEN {alias}.id IS NOT NULL THEN {{'code_personne': {alias}.slug, "
        f"'first_name': {alias}.prenom, 'last_name': {alias}.nom}} END"
    )


def filters(
    code_organe: str, code_groupe: str | None, *, current: bool
) -> tuple[list[str], dict[str, str]]:
    """Membres de l'organe `code_organe`, éventuellement restreints à un groupe politique."""
    params = {"code_organe": code_organe}
    if code_groupe is None:
        condition = "m.date_fin IS NULL" if current else "true"
        join = ""
    else:
        params["code_groupe"] = code_groupe
        condition = (
            f"go.code_organe = $code_groupe AND {concurrent_mandates('m', 'g', current=current)}"
        )
        join = """JOIN mandats g ON g.personne_id = m.personne_id
                  JOIN organes go ON go.id = g.organe_id"""
    exists = f"""EXISTS (
        SELECT 1 FROM mandats m JOIN organes mo ON mo.id = m.organe_id {join}
        WHERE m.personne_id = v_personnes.id AND mo.code_organe = $code_organe AND {condition})"""
    return [exists], params
