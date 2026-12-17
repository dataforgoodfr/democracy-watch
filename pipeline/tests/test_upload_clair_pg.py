"""Copie vers lake.clair_pg : source DuckDB à la place de PostgreSQL, lac local."""

import json
import os
import re
import sys

import duckdb
import pytest

from pipeline import upload_clair_pg
from pipeline.upload_clair_pg import CONTRACT, PIPELINE, check_source, report, upload

SEED = PIPELINE / "tests/fixtures/clair_pg_seed.sql"


@pytest.fixture
def con(tmp_path):
    """`source.public` au contrat (plus une colonne hors contrat) et un lac fichier."""
    connection = duckdb.connect()
    connection.execute("INSTALL ducklake; LOAD ducklake")
    connection.execute(
        f"ATTACH 'ducklake:{tmp_path}/lake.ducklake' AS lake (DATA_PATH '{tmp_path}/data')"
    )
    connection.execute("ATTACH ':memory:' AS source; CREATE SCHEMA source.public")
    for table, columns in json.loads(CONTRACT.read_text()).items():
        definition = ", ".join(f'"{c}" {t}' for c, t in columns.items())
        connection.execute(f'CREATE TABLE source.public."{table}" ({definition}, extra INTEGER)')
    connection.execute(
        "INSERT INTO source.public.votes (scrutin_id) SELECT 's' || i FROM range(100) t(i)"
    )
    yield connection
    connection.close()


def test_contrat_conforme_au_jeu_de_test():
    """Mêmes tables, colonnes et types que le schéma minimal utilisé par les tests."""
    contract = json.loads(CONTRACT.read_text())
    seed = SEED.read_text()
    tables = dict(re.findall(r'CREATE TABLE lake\.clair_pg\."?(\w+)"? \((.*?)\);', seed, re.S))

    assert set(contract) == set(tables)
    for table, columns in contract.items():
        defined = dict(part.replace('"', "").split() for part in tables[table].split(","))
        assert columns.items() <= defined.items(), table


def test_copie_les_colonnes_du_contrat_en_zstd(con, capsys):
    contract = json.loads(CONTRACT.read_text())
    assert check_source(con, contract) == []

    rows = upload(con, contract, replace=False)

    assert rows["votes"] == 100
    columns = con.execute(
        "SELECT column_name FROM duckdb_columns() "
        "WHERE database_name = 'lake' AND table_name = 'votes'"
    ).fetchall()
    assert {c for (c,) in columns} == set(contract["votes"])
    assert report(con, "clair_pg")
    assert re.search(r"votes 100 1 \d+ ZSTD", capsys.readouterr().out)


def test_refuse_d_ecraser_sans_replace(con):
    contract = json.loads(CONTRACT.read_text())
    upload(con, contract, replace=False)
    con.execute("CALL lake.set_option('parquet_compression', 'snappy')")

    with pytest.raises(RuntimeError, match="--replace"):
        upload(con, contract, replace=False)
    # Le refus n'écrit rien dans le catalogue.
    options = con.execute(
        "SELECT value FROM ducklake_options('lake') WHERE option_name = 'parquet_compression'"
    ).fetchall()
    assert options == [("snappy",)]
    assert upload(con, contract, replace=True)["votes"] == 100


def test_ecarts_de_la_source(con):
    contract = json.loads(CONTRACT.read_text())
    con.execute("ALTER TABLE source.public.votes ALTER position TYPE INTEGER")
    assert check_source(con, contract) == ["votes.position : source INTEGER, contrat VARCHAR"]

    con.execute("ALTER TABLE source.public.votes DROP COLUMN par_delegation")
    with pytest.raises(RuntimeError, match="votes.par_delegation"):
        check_source(con, contract)


def test_dry_run_ecrase_la_destination_reelle(tmp_path, monkeypatch):
    """Seul rempart entre un essai (qui force le remplacement) et le lac configuré."""
    real = {
        "DUCKLAKE_CATALOG": "ducklake:postgres:",
        "DUCKLAKE_DATA_PATH": "s3://lac-reel/",
        "DW_PUBLIC_PATH": "s3://public-reel/",
        "S3_ACCESS_KEY_ID": "cle-reelle",
    }
    for name, value in real.items():
        monkeypatch.setenv(name, value)
    seen = {}

    class Stop(Exception):
        pass

    def fake_connect():
        # Première connexion de main() : on relève l'environnement et on s'arrête.
        seen.update({name: os.environ[name] for name in real})
        raise Stop

    monkeypatch.setattr(upload_clair_pg.duckdb, "connect", fake_connect)
    monkeypatch.setattr(sys, "argv", ["upload_clair_pg", "--dry-run", str(tmp_path)])
    with pytest.raises(Stop):
        upload_clair_pg.main()

    root = tmp_path.resolve()
    assert seen == {
        "DUCKLAKE_CATALOG": f"ducklake:{root}/catalog.ducklake",
        "DUCKLAKE_DATA_PATH": f"{root}/data/",
        "DW_PUBLIC_PATH": f"{root}/public",
        "S3_ACCESS_KEY_ID": "",
    }
