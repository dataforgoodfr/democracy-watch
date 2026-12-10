"""Tests de la connexion au DuckLake, sans toucher au vrai catalogue ni à S3."""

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
