"""Écrit .env.lecture : les variables de connexion au DuckLake en lecture, lues dans Kubernetes.

  make lake-env    # compte Postgres en lecture seule (Secret ducklake-lecture)

Pas de repli sur un compte en écriture : sans ce Secret, rien n'est écrit.

Aucune valeur de Secret n'est affichée. Le .env n'est jamais lu ni modifié.
"""

import base64
import os
import subprocess
import sys
import tempfile
from pathlib import Path

TARGET = Path(__file__).resolve().parents[1] / ".env.lecture"
CONTEXT = "d4g-projects"
NAMESPACE = "projet-democracy-watch"
# Secret du compte Postgres en lecture seule.
PG_ACCOUNT = "ducklake-lecture"


class LakeEnvError(Exception):
    """Erreur expliquée à l'utilisateur, sans valeur de Secret."""


def read_secret(name, key):
    """Valeur décodée d'une clé de Secret."""
    command = ["kubectl", "--context", CONTEXT, "--namespace", NAMESPACE]
    command += ["get", "secret", name, "-o", f"jsonpath={{.data.{key}}}"]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise LakeEnvError("kubectl introuvable (voir docs/ducklake/lecture.md)") from None
    except subprocess.TimeoutExpired:
        raise LakeEnvError("kubectl ne répond pas (d4gctl login ?)") from None
    if result.returncode:
        # Seule la sortie d'erreur est reprise : la sortie standard porte les valeurs.
        error = result.stderr.strip()
        if "(NotFound)" in error:
            message = f"Secret {name} introuvable dans {NAMESPACE}"
            if name == PG_ACCOUNT:
                message += (
                    " : le compte en lecture seule (rôle ducklake_lecture) n'est pas encore créé, "
                    "à demander à l'équipe plateforme"
                )
            raise LakeEnvError(message)
        raise LakeEnvError(f"kubectl a échoué sur le Secret {name} : {error}")
    try:
        value = base64.b64decode(result.stdout, validate=True).decode()
    except ValueError:
        raise LakeEnvError(f"Secret {name} : clé {key} illisible") from None
    if not value:
        raise LakeEnvError(f"Secret {name} : clé {key} absente ou vide")
    # Les valeurs sont écrites entre apostrophes (pas d'expansion de `$` par uv).
    if "'" in value or "\n" in value:
        raise LakeEnvError(f"Secret {name} : clé {key} avec apostrophe ou saut de ligne")
    return value


def lake_variables():
    return {
        "DUCKLAKE_PG_HOST": "localhost",
        "DUCKLAKE_PG_PORT": "15432",
        "DUCKLAKE_PG_DATABASE": "ducklake_catalog",
        "DUCKLAKE_PG_USER": read_secret(PG_ACCOUNT, "username"),
        "DUCKLAKE_PG_PASSWORD": read_secret(PG_ACCOUNT, "password"),
        # Vide : un DUCKLAKE_CATALOG local du .env ne remplace pas le catalogue Postgres.
        "DUCKLAKE_CATALOG": "",
        "DUCKLAKE_DATA_PATH": "s3://d4g-projet-democracy-watch-lake/",
        "S3_ACCESS_KEY_ID": read_secret("s3", "ACCESS_KEY_ID"),
        "S3_ACCESS_SECRET_KEY": read_secret("s3", "ACCESS_SECRET_KEY"),
        "S3_ENDPOINT": "s3.fr-par.scw.cloud",
        "S3_REGION": "fr-par",
    }


def write_private(path, variables):
    """Remplace `path` d'un coup, lisible par son seul propriétaire."""
    # mkstemp crée le fichier en mode 600.
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=f"{path.name}.")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as file:
            file.write("# Généré par `make lake-env` : contient des secrets, ne pas partager.\n")
            file.writelines(f"{name}='{value}'\n" for name, value in variables.items())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def main(target=TARGET):
    try:
        write_private(target, lake_variables())
    except LakeEnvError as error:
        print(f"Erreur : {error}. Rien n'a été écrit.", file=sys.stderr)
        return 1
    print(f"{target.name} écrit (mode 600).")
    print("ATTENTION : la clé S3 permet aussi d'écrire et de supprimer dans le bucket.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
