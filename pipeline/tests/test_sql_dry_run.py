"""Tests de dry-run DuckDB sur tables vides pour les requêtes SQL de la pipeline.

Conventions attendues par la découverte automatique des fichiers :
- Adaptateurs : `pipeline/sql/adapters/<source>/<nom_table>.sql`
  (chaque script doit créer la table `main.<nom_table>`).
- Contrôles qualité : `pipeline/sql/checks/<source>/*.sql`.
- Modèle interne : `pipeline/sql/model/**/*.sql`.
- Schémas sources vides : `pipeline/tests/fixtures/<source>_schema.sql`.
"""

from pathlib import Path

import duckdb
import pytest

PIPELINE_SQL_DIR = Path(__file__).resolve().parents[1] / "sql"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"

# Scripts de référentiel du modèle interne (tables de correspondance statiques)
# exécutés avant les adaptateurs qui s'y appuient (ex. `amendements.sql` -> `denouement_libelles`).
REFERENCE_MODEL_SQL = (
    PIPELINE_SQL_DIR / "model" / "legal" / "denouement_libelles.sql",
)
# Tables pré-remplies par ces scripts de référentiel (non vides par construction).
SEEDED_TABLES = {"denouement_libelles"}

# TODO (pour les futurs contributeurs ajoutant de nouveaux fichiers SQL) :
# - Nouvel adaptateur `pipeline/sql/adapters/<source>/<nom_table>.sql` :
#   s'assurer que le script crée `main.<nom_table>` et compléter
#   `pipeline/tests/fixtures/<source>_schema.sql` avec les tables/colonnes sources vides
#   utilisées (ou créer ce fichier DDL vide pour une nouvelle source, ex. `clair_schema.sql`).
# - Nouveau contrôle qualité `pipeline/sql/checks/<source>/*.sql` :
#   pris en compte automatiquement via EXPLAIN après exécution des adaptateurs de la source.
# - Nouveau modèle interne `pipeline/sql/model/**/*.sql` :
#   exécuté automatiquement par ordre alphabétique ; si un script est une table de
#   référentiel lue par un adaptateur, l'ajouter à `REFERENCE_MODEL_SQL` (et à
#   `SEEDED_TABLES` s'il insère des lignes de référence).


def _discover_adapter_sql() -> list[Path]:
    """Retourne les fichiers SQL d'adaptateurs triés par chemin."""
    return sorted((PIPELINE_SQL_DIR / "adapters").glob("*/*.sql"))


def _discover_model_sql() -> list[Path]:
    """Retourne les fichiers SQL du modèle interne triés par chemin."""
    return sorted((PIPELINE_SQL_DIR / "model").rglob("*.sql"))


def _discover_check_sql() -> list[Path]:
    """Retourne les fichiers SQL de contrôles qualité triés par chemin."""
    return sorted((PIPELINE_SQL_DIR / "checks").glob("*/*.sql"))


def _load_source_schema(con: duckdb.DuckDBPyConnection, source: str) -> None:
    """Charge le schéma vide de la source donnée dans la connexion DuckDB."""
    # Chaque dossier sous `adapters/<source>/` ou `checks/<source>/` doit avoir son DDL vide.
    schema_path = FIXTURES_DIR / f"{source}_schema.sql"
    assert schema_path.exists(), f"Schéma source manquant pour '{source}' : {schema_path}"
    con.execute(schema_path.read_text(encoding="utf-8"))


def _load_reference_models(con: duckdb.DuckDBPyConnection) -> None:
    """Charge les tables de référentiel statiques requises par les adaptateurs."""
    for model_path in REFERENCE_MODEL_SQL:
        con.execute(model_path.read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "sql_path",
    _discover_adapter_sql(),
    ids=lambda path: str(path.relative_to(PIPELINE_SQL_DIR)),
)
def test_adapter_sql_dry_run_on_empty_tables(sql_path: Path) -> None:
    """Vérifie qu'un script d'adaptateur s'exécute sans erreur sur des tables sources vides."""
    # Le dossier parent donne le nom de la source et le nom du fichier celui de la table créée.
    source = sql_path.parent.name
    table_name = sql_path.stem

    # Exécuter la requête sur tables vides permet à DuckDB de vérifier syntaxe, colonnes,
    # types et COMMENT ON sans jamais toucher aux bases partagées.
    with duckdb.connect(":memory:") as con:
        _load_source_schema(con, source)
        _load_reference_models(con)
        con.execute(sql_path.read_text(encoding="utf-8"))

        columns = con.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ?
            """,
            [table_name],
        ).fetchall()
        assert columns, f"Table 'main.{table_name}' non créée par {sql_path.name}"

        row_count = con.execute(f'SELECT COUNT(*) FROM "{table_name}"').fetchone()
        assert row_count == (0,)


def test_model_sql_dry_run_on_empty_tables() -> None:
    """Vérifie que les scripts du modèle interne s'exécutent sans erreur sur des tables vides."""
    model_files = _discover_model_sql()
    if not model_files:
        return

    reference_set = set(REFERENCE_MODEL_SQL)
    derived_model_files = [path for path in model_files if path not in reference_set]

    # Les tables de référentiel statiques sont chargées avant les adaptateurs qui les lisent ;
    # les autres tables du modèle interne s'exécutent ensuite sur les adaptateurs.
    with duckdb.connect(":memory:") as con:
        for schema_path in sorted(FIXTURES_DIR.glob("*_schema.sql")):
            con.execute(schema_path.read_text(encoding="utf-8"))

        _load_reference_models(con)

        for adapter_path in _discover_adapter_sql():
            con.execute(adapter_path.read_text(encoding="utf-8"))

        for model_path in derived_model_files:
            con.execute(model_path.read_text(encoding="utf-8"))

        created_tables = {
            row[0]
            for row in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }

        for table_name in sorted(created_tables):
            row_count = con.execute(f'SELECT COUNT(*) FROM "{table_name}"').fetchone()
            if table_name in SEEDED_TABLES:
                assert row_count is not None and row_count[0] > 0
            else:
                assert row_count == (0,)


@pytest.mark.parametrize(
    "sql_path",
    _discover_check_sql(),
    ids=lambda path: str(path.relative_to(PIPELINE_SQL_DIR)),
)
def test_check_sql_explain_on_empty_tables(sql_path: Path) -> None:
    """Vérifie via EXPLAIN la syntaxe et le typage de chaque requête de contrôle qualité."""
    source = sql_path.parent.name

    with duckdb.connect(":memory:") as con:
        _load_source_schema(con, source)
        _load_reference_models(con)

        # Les contrôles qualité interrogent les tables produites par les adaptateurs de la source.
        for adapter_path in sorted((PIPELINE_SQL_DIR / "adapters" / source).glob("*.sql")):
            con.execute(adapter_path.read_text(encoding="utf-8"))

        # `extract_statements` découpe proprement le SQL (sans casser sur les `;` dans les chaînes).
        statements = con.extract_statements(sql_path.read_text(encoding="utf-8"))
        assert statements, f"Aucune instruction SQL détectée dans {sql_path.name}"

        # On utilise EXPLAIN plutôt que l'exécution directe : les checks lèvent volontairement
        # `error(...)` quand les tables sont vides ou ciblent des UID d'un extrait figé,
        # mais EXPLAIN valide quand même le parsing, les colonnes et les types.
        for statement in statements:
            con.execute(f"EXPLAIN {statement.query}")


def test_explain_rejects_unknown_column() -> None:
    """Vérifie qu'EXPLAIN rejette bien une colonne inexistante même sur une table vide."""
    # Méta-test (garde-fou sur le mécanisme DuckDB, indépendant de tout fichier SQL du repo) :
    # `test_check_sql_explain_on_empty_tables` s'appuie sur `EXPLAIN` pour valider les contrôles
    # qualité sans les exécuter. Ce test confirme qu'`EXPLAIN` déclenche effectivement la phase de
    # binding et lève une `BinderException` si une colonne n'existe pas, même avec 0 ligne.
    with duckdb.connect(":memory:") as con:
        con.execute("CREATE TABLE dummy (id INTEGER)")

        with pytest.raises(duckdb.BinderException):
            con.execute("EXPLAIN SELECT colonne_inexistante FROM dummy")
