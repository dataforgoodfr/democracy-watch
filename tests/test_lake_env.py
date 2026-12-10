"""make lake-env : écriture de .env.lecture, avec un faux kubectl (aucun accès au cluster)."""

import base64
import os
import stat

import pytest

from scripts import lake_env

PASSWORD = "faux$mot-de-passe"  # pragma: allowlist secret
S3_SECRET = "fausse-cle-s3"  # pragma: allowlist secret


def encode(value):
    return base64.b64encode(value.encode()).decode()


@pytest.fixture
def kubectl(tmp_path, monkeypatch):
    """Faux kubectl en tête du PATH ; `kubectl(secrets)` fixe les Secrets disponibles."""
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    def install(secrets):
        cases = "".join(
            f"  '{name} jsonpath={{.data.{key}}}') printf %s '{encode(value)}' ;;\n"
            for name, keys in secrets.items()
            for key, value in keys.items()
        )
        script = tmp_path / "kubectl"
        script.write_text(
            "#!/bin/sh\n"
            f'[ "$1 $2 $3 $4" = "--context d4g-projects --namespace {lake_env.NAMESPACE}" ]'
            " || exit 2\n"
            'case "$7 $9" in\n'
            f"{cases}"
            "  *) echo 'Error from server (NotFound): secrets not found' >&2; exit 1 ;;\n"
            "esac\n"
        )
        script.chmod(0o755)

    return install


S3 = {"s3": {"ACCESS_KEY_ID": "faux-id", "ACCESS_SECRET_KEY": S3_SECRET}}
LECTURE = {"ducklake-lecture": {"username": "ducklake_lecture", "password": PASSWORD}}


def test_read_account_writes_private_file(kubectl, tmp_path, capsys):
    kubectl({**LECTURE, **S3})
    target = tmp_path / ".env.lecture"
    target.write_text("ancien")
    target.chmod(0o644)

    assert lake_env.main(target) == 0

    content = target.read_text()
    assert "DUCKLAKE_PG_USER='ducklake_lecture'\n" in content
    assert f"DUCKLAKE_PG_PASSWORD='{PASSWORD}'\n" in content
    assert f"S3_ACCESS_SECRET_KEY='{S3_SECRET}'\n" in content
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    assert list(tmp_path.glob(".env.lecture.*")) == []
    output = "".join(capsys.readouterr())
    assert PASSWORD not in output and S3_SECRET not in output
    assert "clé S3 permet aussi d'écrire" in output


def test_missing_read_account_writes_nothing(kubectl, tmp_path, capsys):
    # Le compte applicatif existe : il ne doit jamais servir de repli.
    kubectl({"base-app": {"username": "app", "password": PASSWORD}, **S3})
    target = tmp_path / ".env.lecture"

    assert lake_env.main(target) == 1

    assert not target.exists()
    assert "équipe plateforme" in capsys.readouterr().err


def test_failure_keeps_previous_file(kubectl, tmp_path):
    kubectl(LECTURE)  # Secret s3 absent
    target = tmp_path / ".env.lecture"
    target.write_text("ancien")

    assert lake_env.main(target) == 1

    assert target.read_text() == "ancien"
