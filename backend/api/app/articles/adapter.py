"""Lecture des articles (vue v_articles)."""

from duckdb import DuckDBPyConnection

from ..core.listing import Listing
from ..dossiers.adapter import ref as dossier_ref
from ..textes.adapter import ref as texte_ref
from .schemas import Article


def public_uid(article: str, texte: str) -> str:
    """Identifiant public : les id internes changent à chaque reconstruction de la base."""
    return f"{texte}.code_texte || '-' || {article}.ordre_place"


VIEW = f"""
CREATE VIEW v_articles AS
SELECT
    {public_uid("a", "t")} AS code_article, a.numero AS number, a.libelle AS label,
    {texte_ref("t")} AS texte, {dossier_ref("d")} AS dossier, a.ordre_place AS ordre_articles,
    a.est_emplacement AS is_placeholder, a.est_supprime AS is_deleted, a.contenu AS content,
    a.alineas AS alineas, t.ordre_dossier AS ordre_textes, d.code_dossier AS code_dossier,
    t.code_texte AS code_texte
FROM articles a
JOIN textes t ON t.id = a.texte_id
JOIN dossiers d ON d.id = t.dossier_id
"""
LISTING = Listing("v_articles", "code_article", "ordre_textes, ordre_articles", Article)


def ref(article: str, texte: str) -> str:
    """STRUCT ArticleRef d'un article joint sous `article`, de texte joint sous `texte`."""
    return (
        f"CASE WHEN {article}.id IS NOT NULL THEN {{'code_article': {public_uid(article, texte)}, "
        f"'number': {article}.numero, 'label': {article}.libelle}} END"
    )


def list_articles(
    db: DuckDBPyConnection,
    *,
    code_dossier: str,
    limit: int,
    offset: int,
    code_texte: str | None = None,
) -> list[Article]:
    """Articles d'un dossier, éventuellement d'un seul texte, dans l'ordre du document."""
    return LISTING.fetch(
        db, limit=limit, offset=offset, code_dossier=code_dossier, code_texte=code_texte
    )
