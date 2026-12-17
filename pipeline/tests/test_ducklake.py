"""Tests de la connexion au DuckLake, sans toucher au vrai catalogue ni à S3."""

import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from pipeline.commit.ducklake.lake import _env, _s3_endpoint, attach_sql


def test_endpoint_s3_sans_schema():
    assert _s3_endpoint("https://s3.fr-par.scw.cloud") == "s3.fr-par.scw.cloud"
    assert _s3_endpoint("s3.fr-par.scw.cloud/") == "s3.fr-par.scw.cloud"


def test_attach_en_lecture_seule_par_defaut():
    sql = attach_sql("s3://bucket", read_only=True)

    assert sql == "ATTACH 'ducklake:postgres:' AS lake (DATA_PATH 's3://bucket/', READ_ONLY)"


def test_attach_en_ecriture():
    assert "READ_ONLY" not in attach_sql("s3://bucket/", read_only=False)


def test_variable_manquante(monkeypatch):
    monkeypatch.delenv("DUCKLAKE_PG_PASSWORD", raising=False)

    with pytest.raises(KeyError, match="DUCKLAKE_PG_PASSWORD"):
        _env("DUCKLAKE_PG_PASSWORD")


def test_valeur_par_defaut(monkeypatch):
    monkeypatch.delenv("S3_REGION", raising=False)

    assert _env("S3_REGION", "fr-par") == "fr-par"


def test_verification_sur_un_catalogue_fichier(tmp_path):
    catalog, data = f"ducklake:{tmp_path}/catalog.ducklake", f"{tmp_path}/data/"
    with duckdb.connect() as con:
        con.execute("INSTALL ducklake; LOAD ducklake")
        con.execute(f"ATTACH '{catalog}' AS lake (DATA_PATH '{data}')")
        con.execute("CREATE TABLE lake.t AS SELECT 1 AS x")

    result = subprocess.run(
        [sys.executable, "-m", "pipeline.commit.ducklake.lake"],
        cwd=Path(__file__).resolve().parents[2],
        env={
            "PATH": os.environ["PATH"],
            "HOME": os.environ["HOME"],
            "DUCKLAKE_CATALOG": catalog,
            "DUCKLAKE_DATA_PATH": data,
        },
        capture_output=True,
        text=True,
        timeout=180,
    )

    assert result.returncode == 0, result.stderr
    assert "dernier snapshot : 1" in result.stdout
    assert "tables : ['t']" in result.stdout
