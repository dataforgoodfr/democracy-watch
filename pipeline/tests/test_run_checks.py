"""Tests unitaires de l'exécuteur SQL DuckDB (`pipeline.run_checks`).

Rôle de ce fichier :
    Vérifier `pipeline/run_checks.py` via `pytest`, hors données métier et scripts `pipeline/sql/`.

Principe d'isolation :
    - Aucun accès à la vraie base Postgres, à Meilisearch ou à un extrait DuckDB réel.
    - Une base DuckDB miniature est générée dans `tmp_path` pour tester l'exécution SQL réelle.
    - Attachement Postgres simulé via `FakeConnection` (enregistre les requêtes `attach_source`).

Tests exécutés et vérifications effectuées (10 tests répartis en 4 thèmes) :
    1. Mode et découverte des fichiers SQL :
       - `test_resolve_mode_defaults_from_source` : défaut (`extract`/`live`) et `--mode`.
       - `test_discover_sql_files_filters_extract_tests_in_live_mode` : filtre `*_extract.sql` en
         mode `live`, inclusion en `extract`, erreur si source inconnue.
    2. Exécution des adaptateurs et des contrôles :
       - `test_run_pipeline_checks_live_and_extract` : exécution en modes `live`, `extract` et auto.
       - `test_run_pipeline_checks_reports_all_failures_and_exits_nonzero` : continue après un échec
         pour lister toutes les erreurs et retourne le code de sortie `1`.
       - `test_failing_adapter_raises_with_filename` : remonte `[ADAPTER] <fichier>` et code `1`.
    3. Options CLI et variables d'environnement :
       - `test_main_validation_and_env_fallback` : validation des sources, repli sur
         `PIPELINE_DUCKDB_PATH` et priorité des options CLI sur l'environnement.
    4. Attachement des sources (Postgres / DuckDB) et schémas :
       - `test_attach_source_postgres_read_only` : `READ_ONLY`, vues locales et exclusion des
         schémas système (`pg_toast`, etc.).
       - `test_attach_source_postgres_public_schema_sets_search_path` : schéma `public` (CLAIR)
         lisible sans préfixe via `search_path`, sans bloquer `CREATE OR REPLACE TABLE`.
       - `test_attach_source_duckdb_main_schema_tables` : tables `main` lisibles sans préfixe.
       - `test_attach_source_exposes_source_views` : vues SQL exposées comme les tables de base.
"""

from pathlib import Path
from typing import Any

import duckdb
import pytest

from pipeline import run_checks


def _build_fixture_workspace(tmp_path: Path, *, failing_check: bool = False) -> tuple[Path, Path]:
    """Crée une base DuckDB synthétique et des scripts SQL minimaux dans `tmp_path`."""
    db_path = tmp_path / "source.duckdb"
    with duckdb.connect(str(db_path)) as con:
        # Schéma non-système pour vérifier que `attach_source` crée bien les vues associées.
        con.execute("CREATE SCHEMA raw_src")
        con.execute("CREATE TABLE raw_src.items (id INTEGER, label VARCHAR)")
        con.execute("INSERT INTO raw_src.items VALUES (1, 'alpha'), (2, 'beta')")

    sql_dir = tmp_path / "sql"
    adapters_dir, checks_dir = sql_dir / "adapters" / "sample", sql_dir / "checks" / "sample"
    adapters_dir.mkdir(parents=True)
    checks_dir.mkdir(parents=True)

    # Adaptateur minimal qui matérialise la table `items` dans la session mémoire.
    (adapters_dir / "items.sql").write_text(
        "CREATE OR REPLACE TABLE items AS SELECT id, label FROM raw_src.items;", encoding="utf-8"
    )
    if failing_check:
        # Simule un invariant SQL violé via la fonction DuckDB `error(...)`.
        (checks_dir / "test_a_fail.sql").write_text(
            "SELECT error('FAIL [boom]: invariant rompu') FROM (SELECT 1) t;\nSELECT 'PASS';",
            encoding="utf-8",
        )
    # Contrôle générique (exécuté en mode `live` et `extract`).
    (checks_dir / "test_b_items.sql").write_text(
        "SELECT error('FAIL [empty]') FROM (SELECT COUNT(*) AS c FROM items) t WHERE c = 0;\n"
        "SELECT 'PASS: ' || COUNT(*) || ' items' FROM items;",
        encoding="utf-8",
    )
    # Contrôle figé sur l'extrait DuckDB (suffixe `_extract.sql`, exclu en mode `live`).
    (checks_dir / "test_b_items_extract.sql").write_text(
        "SELECT error('FAIL [extract]') FROM items WHERE id = 1 AND label != 'alpha';\n"
        "SELECT 'PASS: extrait DuckDB';",
        encoding="utf-8",
    )
    return db_path, sql_dir


# ---------------------------------------------------------------------------
# 1. Mode et découverte des fichiers SQL
# ---------------------------------------------------------------------------


def test_resolve_mode_defaults_from_source() -> None:
    """Vérifie le mode par défaut (`extract` pour DuckDB, `live` pour Postgres) et `--mode`."""
    assert run_checks.resolve_mode(None, duckdb_path=Path("x.duckdb")) == "extract"
    assert run_checks.resolve_mode(None, postgres_dsn="dbname=x") == "live"
    assert run_checks.resolve_mode("live", duckdb_path=Path("x.duckdb")) == "live"
    assert run_checks.resolve_mode("extract", postgres_dsn="dbname=x") == "extract"


def test_discover_sql_files_filters_extract_tests_in_live_mode(tmp_path: Path) -> None:
    """Vérifie le filtrage des `*_extract.sql` en mode `live` et l'erreur sur source vide."""
    _, sql_dir = _build_fixture_workspace(tmp_path)

    adapters_live, checks_live = run_checks.discover_sql_files(sql_dir, "sample", "live")
    assert [p.name for p in adapters_live] == ["items.sql"]
    assert [p.name for p in checks_live] == ["test_b_items.sql"]

    _, checks_extract = run_checks.discover_sql_files(sql_dir, "sample", "extract")
    assert [p.name for p in checks_extract] == ["test_b_items.sql", "test_b_items_extract.sql"]

    # Une source sans scripts SQL doit lever une erreur explicite plutôt que réussir à vide.
    with pytest.raises(FileNotFoundError, match="adaptateur"):
        run_checks.discover_sql_files(sql_dir, "unknown_source", "live")


# ---------------------------------------------------------------------------
# 2. Exécution des adaptateurs et des contrôles
# ---------------------------------------------------------------------------


def test_run_pipeline_checks_live_and_extract(tmp_path: Path) -> None:
    """Vérifie adaptateur + contrôles de bout en bout en mode live, extract et auto."""
    db_path, sql_dir = _build_fixture_workspace(tmp_path)

    # En mode `live`, seul le contrôle générique tourne et renvoie son message `PASS`.
    live_res = run_checks.run_pipeline_checks(
        duckdb_path=db_path, source="sample", mode="live", sql_dir=sql_dir
    )
    assert len(live_res) == 1 and live_res[0].passed and live_res[0].message == "PASS: 2 items"

    # En mode `extract`, le contrôle générique et le contrôle figé tournent tous les deux.
    extract_res = run_checks.run_pipeline_checks(
        duckdb_path=db_path, source="sample", mode="extract", sql_dir=sql_dir
    )
    assert [r.name for r in extract_res] == ["test_b_items.sql", "test_b_items_extract.sql"]
    assert all(r.passed for r in extract_res)

    # Sans `mode` explicite, un chemin DuckDB bascule automatiquement sur `extract`.
    default_res = run_checks.run_pipeline_checks(
        duckdb_path=db_path, source="sample", sql_dir=sql_dir
    )
    assert [r.name for r in default_res] == ["test_b_items.sql", "test_b_items_extract.sql"]


def test_run_pipeline_checks_reports_all_failures_and_exits_nonzero(tmp_path: Path) -> None:
    """Vérifie qu'un contrôle en échec n'interrompt pas les suivants et sort en erreur (`1`)."""
    db_path, sql_dir = _build_fixture_workspace(tmp_path, failing_check=True)

    results = run_checks.run_pipeline_checks(
        duckdb_path=db_path, source="sample", mode="live", sql_dir=sql_dir
    )
    # Le premier fichier échoue mais le second est quand même exécuté et validé.
    assert [(r.name, r.passed) for r in results] == [
        ("test_a_fail.sql", False),
        ("test_b_items.sql", True),
    ]
    assert "FAIL [boom]" in results[0].message

    # La CLI doit renvoyer le code de sortie 1 pour faire échouer la CI.
    with pytest.raises(SystemExit) as exc_info:
        run_checks.main(
            ["--duckdb-path", str(db_path), "--source", "sample", "--sql-dir", str(sql_dir)]
        )
    assert exc_info.value.code == 1


def test_failing_adapter_raises_with_filename(tmp_path: Path) -> None:
    """Vérifie qu'une erreur SQL dans un adaptateur remonte son nom et fait échouer la CLI."""
    db_path, sql_dir = _build_fixture_workspace(tmp_path)
    (sql_dir / "adapters" / "sample" / "broken.sql").write_text(
        "CREATE OR REPLACE TABLE broken AS SELECT * FROM raw_src.missing_table;",
        encoding="utf-8",
    )

    with pytest.raises(duckdb.Error, match=r"\[ADAPTER\] broken\.sql"):
        run_checks.run_pipeline_checks(
            duckdb_path=db_path, source="sample", mode="live", sql_dir=sql_dir
        )

    with pytest.raises(SystemExit) as exc_info:
        run_checks.main(
            ["--duckdb-path", str(db_path), "--source", "sample", "--sql-dir", str(sql_dir)]
        )
    assert "[ADAPTER] broken.sql" in str(exc_info.value)


# ---------------------------------------------------------------------------
# 3. Options CLI et variables d'environnement
# ---------------------------------------------------------------------------


def test_main_validation_and_env_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Vérifie la validation CLI (0/2 sources, fichier absent) et la priorité sur l'env."""
    db_path, sql_dir = _build_fixture_workspace(tmp_path)
    monkeypatch.delenv("PIPELINE_DUCKDB_PATH", raising=False)
    monkeypatch.delenv("PIPELINE_POSTGRES_DSN", raising=False)

    # Aucune source fournie -> erreur explicite.
    with pytest.raises(SystemExit, match="exactement une source"):
        run_checks.main(["--source", "sample", "--sql-dir", str(sql_dir)])

    # Deux sources fournies simultanément -> erreur explicite.
    with pytest.raises(SystemExit, match="exactement une source"):
        run_checks.main(
            [
                "--duckdb-path",
                str(db_path),
                "--postgres-dsn",
                "dbname=example host=localhost",
                "--source",
                "sample",
                "--sql-dir",
                str(sql_dir),
            ]
        )

    # Fichier DuckDB inexistant -> erreur explicite.
    with pytest.raises(SystemExit, match="introuvable"):
        run_checks.main(
            [
                "--duckdb-path",
                str(tmp_path / "absent.duckdb"),
                "--source",
                "sample",
                "--sql-dir",
                str(sql_dir),
            ]
        )

    # Sans `--duckdb-path`, la CLI lit `PIPELINE_DUCKDB_PATH` et choisit `mode=extract` par défaut.
    monkeypatch.setenv("PIPELINE_DUCKDB_PATH", str(db_path))
    run_checks.main(["--source", "sample", "--sql-dir", str(sql_dir)])
    captured = capsys.readouterr()
    assert "mode=extract" in captured.out

    # Une option CLI explicite prime sur la variable d'environnement opposée.
    monkeypatch.delenv("PIPELINE_DUCKDB_PATH", raising=False)
    monkeypatch.setenv("PIPELINE_POSTGRES_DSN", "dbname=ignored host=localhost")
    run_checks.main(
        ["--duckdb-path", str(db_path), "--source", "sample", "--sql-dir", str(sql_dir)]
    )
    captured = capsys.readouterr()
    assert "mode=extract" in captured.out


# ---------------------------------------------------------------------------
# 4. Attachement des sources (Postgres / DuckDB) et schémas
# ---------------------------------------------------------------------------


def test_attach_source_postgres_read_only() -> None:
    """Vérifie l'attachement Postgres en `READ_ONLY`, les vues et le filtrage système."""

    class FakeCursor:
        def __init__(self, rows: list[tuple[str, str]]) -> None:
            self._rows = rows

        def fetchall(self) -> list[tuple[str, str]]:
            return self._rows

    class FakeConnection:
        """Simule une connexion DuckDB pour inspecter les requêtes SQL générées."""

        def __init__(self) -> None:
            self.queries: list[str] = []

        def execute(self, query: str) -> FakeCursor:
            self.queries.append(" ".join(query.split()))
            if "FROM information_schema.tables" in query:
                return FakeCursor([("assemblee", "dossiers"), ("tisseuse", "search")])
            return FakeCursor([])

    fake_con: Any = FakeConnection()
    run_checks.attach_source(fake_con, postgres_dsn="dbname=example host=localhost")

    assert fake_con.queries[:2] == [
        "INSTALL postgres; LOAD postgres;",
        "ATTACH 'dbname=example host=localhost' AS src (TYPE postgres, READ_ONLY)",
    ]
    assert 'CREATE SCHEMA IF NOT EXISTS "assemblee"' in fake_con.queries
    assert (
        'CREATE VIEW "assemblee"."dossiers" AS SELECT * FROM src."assemblee"."dossiers"'
        in fake_con.queries
    )
    assert (
        'CREATE VIEW "tisseuse"."search" AS SELECT * FROM src."tisseuse"."search"'
        in fake_con.queries
    )
    assert any("'pg_toast'" in q for q in fake_con.queries if "FROM information_schema.tables" in q)
    assert not any(q.startswith("SET search_path") for q in fake_con.queries)


def test_attach_source_postgres_public_schema_sets_search_path(tmp_path: Path) -> None:
    """Un schéma source `public` active `search_path = 'memory.main,memory.public'`."""

    class FakeCursor:
        def __init__(self, rows: list[tuple[str, str]]) -> None:
            self._rows = rows

        def fetchall(self) -> list[tuple[str, str]]:
            return self._rows

    class FakeConnection:
        def __init__(self) -> None:
            self.queries: list[str] = []

        def execute(self, query: str) -> FakeCursor:
            self.queries.append(" ".join(query.split()))
            if "FROM information_schema.tables" in query:
                return FakeCursor([("public", "records")])
            return FakeCursor([])

    fake_con: Any = FakeConnection()
    run_checks.attach_source(fake_con, postgres_dsn="dbname=clair host=localhost")

    assert fake_con.queries == [
        "INSTALL postgres; LOAD postgres;",
        "ATTACH 'dbname=clair host=localhost' AS src (TYPE postgres, READ_ONLY)",
        "SELECT table_schema, table_name FROM information_schema.tables "
        "WHERE table_catalog = 'src' "
        "AND table_schema NOT IN ('main', 'pg_catalog', 'information_schema', 'pg_toast') "
        "ORDER BY table_schema, table_name",
        'CREATE SCHEMA IF NOT EXISTS "public"',
        'CREATE VIEW "public"."records" AS SELECT * FROM src."public"."records"',
        "SET search_path = 'memory.main,memory.public'",
    ]

    # Vérification de bout en bout avec une vraie base contenant un schéma `public` :
    # l'adaptateur lit `records` sans préfixe puis crée sa table `records` dans `main`.
    db_path = tmp_path / "public_src.duckdb"
    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE SCHEMA public")
        con.execute("CREATE TABLE public.records (id INTEGER, label VARCHAR)")
        con.execute("INSERT INTO public.records VALUES (1, 'ok')")

    sql_dir = tmp_path / "sql"
    adapters_dir, checks_dir = sql_dir / "adapters" / "clair", sql_dir / "checks" / "clair"
    adapters_dir.mkdir(parents=True)
    checks_dir.mkdir(parents=True)
    (adapters_dir / "records.sql").write_text(
        "CREATE OR REPLACE TABLE records AS SELECT id, label FROM records;", encoding="utf-8"
    )
    (checks_dir / "test_records.sql").write_text(
        "SELECT error('FAIL') FROM (SELECT COUNT(*) AS c FROM records) t WHERE c != 1;\n"
        "SELECT 'PASS: ' || COUNT(*) || ' record' FROM records;",
        encoding="utf-8",
    )

    results = run_checks.run_pipeline_checks(
        duckdb_path=db_path, source="clair", mode="live", sql_dir=sql_dir
    )
    assert len(results) == 1 and results[0].passed and results[0].message == "PASS: 1 record"


def test_attach_source_duckdb_main_schema_tables(tmp_path: Path) -> None:
    """Vérifie que les tables du schéma `main` d'un extrait DuckDB sont lisibles sans préfixe."""
    db_path = tmp_path / "main_extract.duckdb"
    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE TABLE records (id INTEGER, label VARCHAR)")
        con.execute("INSERT INTO records VALUES (1, 'alpha'), (2, 'beta')")

    sql_dir = tmp_path / "sql"
    adapters_dir, checks_dir = sql_dir / "adapters" / "clair", sql_dir / "checks" / "clair"
    adapters_dir.mkdir(parents=True)
    checks_dir.mkdir(parents=True)
    (adapters_dir / "records.sql").write_text(
        "CREATE OR REPLACE TABLE records AS SELECT id * 10 AS id, label FROM records;",
        encoding="utf-8",
    )
    (checks_dir / "test_records.sql").write_text(
        "SELECT error('FAIL') FROM (SELECT SUM(id) AS s FROM records) t WHERE s != 30;\n"
        "SELECT 'PASS: sum=' || SUM(id) FROM records;",
        encoding="utf-8",
    )
    (checks_dir / "test_records_extract.sql").write_text(
        "SELECT error('FAIL [extract]') FROM records WHERE id = 10 AND label != 'alpha';\n"
        "SELECT 'PASS: extract';",
        encoding="utf-8",
    )

    results = run_checks.run_pipeline_checks(duckdb_path=db_path, source="clair", sql_dir=sql_dir)
    assert [(r.name, r.passed, r.message) for r in results] == [
        ("test_records.sql", True, "PASS: sum=30"),
        ("test_records_extract.sql", True, "PASS: extract"),
    ]


def test_attach_source_exposes_source_views(tmp_path: Path) -> None:
    """Vérifie que les vues SQL d'un schéma non-système de la source sont exposées."""
    db_path = tmp_path / "views_src.duckdb"
    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE SCHEMA raw_src")
        con.execute("CREATE TABLE raw_src.items (id INTEGER, label VARCHAR)")
        con.execute("INSERT INTO raw_src.items VALUES (1, 'alpha'), (2, 'beta')")
        con.execute(
            "CREATE VIEW raw_src.items_view AS SELECT id, upper(label) AS label FROM raw_src.items"
        )

    sql_dir = tmp_path / "sql"
    adapters_dir, checks_dir = sql_dir / "adapters" / "sample", sql_dir / "checks" / "sample"
    adapters_dir.mkdir(parents=True)
    checks_dir.mkdir(parents=True)
    (adapters_dir / "items_from_view.sql").write_text(
        "CREATE OR REPLACE TABLE items_upper AS SELECT id, label FROM raw_src.items_view;",
        encoding="utf-8",
    )
    (checks_dir / "test_items_view.sql").write_text(
        "SELECT error('FAIL') FROM (SELECT COUNT(*) AS c FROM items_upper "
        "WHERE label = 'ALPHA') t WHERE c != 1;\n"
        "SELECT 'PASS: ' || COUNT(*) || ' views rows' FROM items_upper;",
        encoding="utf-8",
    )

    results = run_checks.run_pipeline_checks(
        duckdb_path=db_path, source="sample", mode="live", sql_dir=sql_dir
    )
    assert len(results) == 1
    assert results[0].passed
    assert results[0].message == "PASS: 2 views rows"
