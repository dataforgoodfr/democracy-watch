"""Un seul jeu de noms pour le lac et son S3 : DUCKLAKE_* et S3_*."""

from pathlib import Path

PIPELINE = Path(__file__).resolve().parents[1]


def test_secret_s3_depuis_les_variables_s3(monkeypatch):
    monkeypatch.syspath_prepend(str(PIPELINE))
    import run

    monkeypatch.setenv("S3_ACCESS_KEY_ID", "cle")
    monkeypatch.setenv("S3_ACCESS_SECRET_KEY", "factice")
    monkeypatch.setenv("S3_ENDPOINT", "https://s3.example.test/")
    monkeypatch.setenv("S3_REGION", "fr-par")
    monkeypatch.delenv("S3_URL_STYLE", raising=False)

    with run.connect() as con:
        row = con.execute(
            "SELECT secret_string FROM duckdb_secrets() WHERE lower(name) = 'dw_s3'"
        ).fetchall()[0][0]

    assert "endpoint=s3.example.test;" in row
    assert "key_id=cle;" in row
    assert "url_style=path" in row
    assert "factice" not in row
