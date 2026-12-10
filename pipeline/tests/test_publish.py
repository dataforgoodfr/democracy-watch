"""Tests de la publication : modèles `.tmpl`, fusion et remplacement complet.

DuckLake local (fichier + dossier de données temporaires), sans réseau ni Postgres.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

PIPELINE = Path(__file__).resolve().parents[1]
SQL = PIPELINE / "sql" / "50_commit"


@pytest.fixture
def run(monkeypatch):
    monkeypatch.syspath_prepend(str(PIPELINE))
    import run

    return run


@pytest.fixture
def con(tmp_path):
    """Connexion avec lac DuckLake local, base staging, et un mini-modèle dans staging.s."""
    connection = duckdb.connect()
    connection.execute("INSTALL ducklake; LOAD ducklake")
    connection.execute(
        f"ATTACH 'ducklake:{tmp_path}/lake.ducklake' AS lake (DATA_PATH '{tmp_path}/data')"
    )
    connection.execute(f"ATTACH '{tmp_path}/staging.duckdb' AS staging")
    connection.execute("CREATE SCHEMA staging.s")
    connection.execute("USE staging.s")
    connection.execute("""
        CREATE TYPE statut AS ENUM ('a', 'b');
        CREATE TABLE dossiers (id INTEGER PRIMARY KEY, titre VARCHAR, statut statut,
                               source_hash VARCHAR);
        CREATE TABLE liens (a INTEGER, b INTEGER, rang SMALLINT, PRIMARY KEY (a, b));
        CREATE TABLE checks (check_name VARCHAR, anomaly_count BIGINT);
        SET VARIABLE dw_run_id = 'r1';
    """)
    yield connection
    connection.close()


def model(run, con):
    return run.model_tables(con, "s")


def lake(con, sql):
    return con.execute(sql).fetchall()


def test_template_values_enum_hash_and_composite_key(run):
    columns = [("id", "INTEGER"), ("titre", "VARCHAR"), ("statut", "ENUM('a', 'b')"),
               ("source_hash", "VARCHAR")]  # fmt: skip
    values = run.table_template_values(columns, ["id"], "s", "dossiers")
    assert values["columns"] == ('"id", "titre", "statut"::VARCHAR AS "statut", "source_hash"')
    assert values["key"] == '"id"'
    assert values["changed"] == (
        'd."titre" IS DISTINCT FROM s."titre" OR d."statut" IS DISTINCT FROM s."statut"'
        ' OR d."source_hash" IS DISTINCT FROM s."source_hash"'
    )

    technical = [("id", "INTEGER"), ("CREATED_AT", "TIMESTAMP"), ("updated_at", "TIMESTAMP"),
                 ("IMPORT_ID", "INTEGER")]  # fmt: skip
    assert run.table_template_values(technical, ["id"], "s", "t")["changed"] == "false"

    values = run.table_template_values([("a", "INTEGER"), ("b", "INTEGER"), ("rang", "SMALLINT")],
                                       ["a", "b"], "s", "liens")  # fmt: skip
    assert values["key"] == '"a", "b"'
    assert values["changed"] == 'd."rang" IS DISTINCT FROM s."rang"'


def test_render_replaces_every_placeholder(run):
    values = run.table_template_values([("id", "INTEGER"), ("x", "VARCHAR")], ["id"], "s", "t")
    for name in ("merge", "replace"):
        text = run.render(SQL / f"10_ducklake/{name}.sql.tmpl", **values)
        assert "{" not in text, text
        assert "lake.dw_s.t" in text and '"id"' in text
    assert "MERGE INTO" in (SQL / "10_ducklake/merge.sql.tmpl").read_text()
    assert "MERGE INTO" not in (SQL / "10_ducklake/replace.sql.tmpl").read_text()


def test_model_tables_reads_keys_and_columns(run, con):
    tables = model(run, con)
    assert tables["dossiers"]["key"] == ["id"]
    assert tables["liens"]["key"] == ["a", "b"]
    assert ("statut", "ENUM('a', 'b')") in tables["dossiers"]["columns"]


def test_merge_then_full_refresh(run, con):
    con.execute("""
        INSERT INTO dossiers VALUES (1, 'un', 'a', 'h1'), (2, 'deux', 'b', 'h2');
        INSERT INTO liens VALUES (1, 1, 1), (1, 2, 2);
    """)
    tables = model(run, con)
    run.publish_tables(con, "s", tables, list(tables), full_refresh=False)
    assert lake(con, "SELECT id, titre, statut FROM lake.dw_s.dossiers ORDER BY id") == [
        (1, "un", "a"),
        (2, "deux", "b"),
    ]

    # 1 : titre changé SANS changement de source_hash ; 2 : supprimé ; 3 : ajouté.
    con.execute("""
        UPDATE dossiers SET titre = 'UN' WHERE id = 1;
        DELETE FROM dossiers WHERE id = 2;
        INSERT INTO dossiers VALUES (3, 'trois', 'a', 'h3');
        UPDATE liens SET rang = 9 WHERE b = 1;
        DELETE FROM liens WHERE b = 2;
    """)
    run.publish_tables(con, "s", tables, list(tables), full_refresh=False)
    # Fusion : une colonne modifiée est publiée, même à source_hash égal.
    assert lake(con, "SELECT id, titre FROM lake.dw_s.dossiers ORDER BY id") == [
        (1, "UN"),
        (3, "trois"),
    ]
    # Sans source_hash : toutes les colonnes hors clé sont comparées.
    assert lake(con, "SELECT a, b, rang FROM lake.dw_s.liens") == [(1, 1, 9)]

    run.publish_tables(con, "s", tables, list(tables), full_refresh=True)
    assert lake(con, "SELECT id, titre FROM lake.dw_s.dossiers ORDER BY id") == [
        (1, "UN"),
        (3, "trois"),
    ]
    assert lake(con, "SELECT count(*) FROM lake.dw_s.checks") == [(0,)]


def test_tables_subset_and_unknown_table(run, con):
    con.execute(
        "INSERT INTO dossiers VALUES (1, 'un', 'a', 'h1'); INSERT INTO liens VALUES (1, 1, 1)"
    )
    tables = model(run, con)
    run.publish_tables(con, "s", tables, ["dossiers"], full_refresh=False)
    names = {
        r[0] for r in lake(con, "SELECT table_name FROM duckdb_tables() WHERE database_name='lake'")
    }
    assert names == {"dossiers", "checks"}
    with pytest.raises(ValueError, match="inconnue.*nope"):
        run.publish_tables(con, "s", tables, ["nope"], full_refresh=False)


def test_merge_detects_column_drift_and_full_refresh_recreates(run, con):
    con.execute("INSERT INTO dossiers VALUES (1, 'un', 'a', 'h1')")
    tables = model(run, con)
    run.publish_tables(con, "s", tables, ["dossiers"], full_refresh=False)

    con.execute("ALTER TABLE dossiers ADD COLUMN ajout INTEGER")
    tables = model(run, con)
    with pytest.raises(RuntimeError, match="ajout.*--full-refresh"):
        run.publish_tables(con, "s", tables, ["dossiers"], full_refresh=False)

    run.publish_tables(con, "s", tables, ["dossiers"], full_refresh=True)
    assert lake(con, "SELECT id, ajout FROM lake.dw_s.dossiers") == [(1, None)]
    run.publish_tables(con, "s", tables, ["dossiers"], full_refresh=False)


def test_export_ignores_orphan_lake_table(run, con, tmp_path):
    tables = model(run, con)
    run.publish_tables(con, "s", tables, list(tables), full_refresh=False)
    con.execute("CREATE TABLE lake.dw_s.orpheline (x INTEGER)")
    public = tmp_path / "pub"
    (public / "s" / "lots" / "r1").mkdir(parents=True)
    (public / "s" / "manifests").mkdir()
    con.execute("SET VARIABLE dw_public_path = $p", {"p": str(public)})
    run.export_public(con, "s", tables)
    names = sorted(p.stem for p in (public / "s" / "lots" / "r1").iterdir())
    assert names == ["checks", "dossiers", "liens"]


def test_export_lists_every_published_table_in_manifest(run, con, tmp_path):
    con.execute(
        "INSERT INTO dossiers VALUES (1, 'un', 'a', 'h1'); INSERT INTO liens VALUES (1, 1, 1)"
    )
    tables = model(run, con)
    run.publish_tables(con, "s", tables, list(tables), full_refresh=False)
    public = tmp_path / "pub"
    (public / "s" / "lots" / "r1").mkdir(parents=True)
    (public / "s" / "manifests").mkdir()
    con.execute("SET VARIABLE dw_public_path = $p", {"p": str(public)})
    run.export_public(con, "s", tables)
    lot = public / "s" / "lots" / "r1"
    assert sorted(p.name for p in lot.iterdir()) == [
        "checks.parquet",
        "dossiers.parquet",
        "liens.parquet",
    ]
    manifest = json.loads(next((public / "s" / "manifests").iterdir()).read_text())
    assert sorted(manifest["files"]) == [
        f"lots/r1/{n}" for n in sorted(p.name for p in lot.iterdir())
    ]


def cli(tmp_path, *args):
    source = tmp_path / "src"
    source.mkdir(exist_ok=True)
    target = str(source / "dossiers.parquet").replace("'", "''")
    duckdb.execute(f"COPY (SELECT 'DLR5L17N1' AS uid, 'a' AS titre) TO '{target}' (FORMAT parquet)")
    env = {
        "PATH": os.environ["PATH"],
        "HOME": os.environ["HOME"],
        "DUCKLAKE_CATALOG": f"ducklake:{tmp_path}/catalog.ducklake",
        "DUCKLAKE_DATA_PATH": f"{tmp_path}/lake",
        "DW_PUBLIC_PATH": f"{tmp_path}/public",
        "DW_SOURCE_CANUTES_PATH": str(source),
    }
    return subprocess.run(
        [sys.executable, str(PIPELINE / "run.py"), "canutes", *args],
        env=env, capture_output=True, text=True, timeout=180,
    )  # fmt: skip


def test_cli_tables_and_full_refresh(tmp_path):
    result = cli(tmp_path, "--tables", "dossiers")
    assert result.returncode == 0, result.stderr
    lot = next((tmp_path / "public/canutes/lots").iterdir())
    assert sorted(p.name for p in lot.iterdir()) == ["DOSSIERS.parquet", "checks.parquet"]

    result = cli(tmp_path, "--tables", "dossiers", "--full-refresh")
    assert result.returncode == 0, result.stderr

    result = cli(tmp_path, "--tables", "nope")
    assert result.returncode == 1
    assert "nope" in result.stderr


def test_cli_publishes_the_whole_model_by_default(tmp_path):
    result = cli(tmp_path)
    assert result.returncode == 0, result.stderr
    lot = next((tmp_path / "public/canutes/lots").iterdir())
    names = {p.stem for p in lot.iterdir()}
    assert len(names) == 29 and {"DOSSIERS", "AMENDEMENTS", "checks"} <= names
    with duckdb.connect() as con:
        con.execute("INSTALL ducklake; LOAD ducklake")
        con.execute(f"ATTACH 'ducklake:{tmp_path}/catalog.ducklake' AS lake (READ_ONLY)")
        options = con.execute("SELECT option_name, value FROM lake.options()").fetchall()
    assert ("parquet_compression", "zstd") in options
    assert not list((PIPELINE / "build").glob("run_*"))


def test_list_column_merge_and_full_refresh(run, con, tmp_path):
    con.execute("""
        CREATE TABLE articles (id INTEGER PRIMARY KEY, alineas VARCHAR[]);
        INSERT INTO articles VALUES (1, ['I. – Un.', 'II. – Deux.']), (2, NULL), (3, []);
    """)
    tables = model(run, con)
    run.publish_tables(con, "s", tables, ["articles"], full_refresh=False)
    query = "SELECT id, alineas FROM lake.dw_s.articles ORDER BY id"
    assert lake(con, query) == [(1, ["I. – Un.", "II. – Deux."]), (2, None), (3, [])]

    con.execute("UPDATE articles SET alineas = ['I. – Un.'] WHERE id = 1")
    run.publish_tables(con, "s", tables, ["articles"], full_refresh=False)
    assert lake(con, query) == [(1, ["I. – Un."]), (2, None), (3, [])]

    run.publish_tables(con, "s", tables, ["articles"], full_refresh=True)
    assert lake(con, query) == [(1, ["I. – Un."]), (2, None), (3, [])]
    # Export Parquet : le type liste est conservé.
    target = tmp_path / "articles.parquet"
    con.execute(
        f"COPY (SELECT * FROM lake.dw_s.articles ORDER BY id) TO '{target}' (FORMAT parquet)"
    )
    assert lake(con, f"SELECT alineas FROM '{target}' WHERE id = 1") == [(["I. – Un."],)]
