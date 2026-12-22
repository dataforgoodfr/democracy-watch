"""Connexion au DuckLake : catalogue Postgres (base ducklake_catalog) et Parquet sur S3.

Paramètres lus dans l'environnement, par exemple depuis le .env :
  DUCKLAKE_PG_HOST, DUCKLAKE_PG_PORT, DUCKLAKE_PG_DATABASE, DUCKLAKE_PG_USER,
  DUCKLAKE_PG_PASSWORD, DUCKLAKE_DATA_PATH,
  S3_ACCESS_KEY_ID, S3_ACCESS_SECRET_KEY, S3_ENDPOINT, S3_REGION.
Les variables S3_* reprennent les clés du Secret `s3` du namespace, préfixées par S3_.

Vérification rapide (lecture seule) :
  uv run --env-file .env python -m pipeline.commit.ducklake.lake
"""

import os

import duckdb

LAKE = "lake"


def _env(name, default=None):
    """Variable d'environnement obligatoire, sauf si elle a une valeur par défaut."""
    value = os.environ.get(name, default)
    if not value:
        raise KeyError(f"variable d'environnement manquante : {name}")
    return value


def _s3_endpoint(endpoint):
    """DuckDB attend l'hôte seul : on retire le schéma (https://) du Secret `s3`."""
    return endpoint.split("://", 1)[-1].rstrip("/")


def connect(read_only=True):
    """Connexion DuckDB avec le lake attaché sous le nom `lake`.

    Lecture seule par défaut : il faut demander explicitement l'écriture.
    """
    con = duckdb.connect()
    for extension in ("ducklake", "postgres", "httpfs"):
        con.install_extension(extension)
        con.load_extension(extension)

    con.execute(
        "CREATE SECRET (TYPE s3, KEY_ID $key_id, SECRET $secret, REGION $region, "
        "ENDPOINT $endpoint, URL_STYLE 'path')",
        {
            "key_id": _env("S3_ACCESS_KEY_ID"),
            "secret": _env("S3_ACCESS_SECRET_KEY"),
            "region": _env("S3_REGION", "fr-par"),
            "endpoint": _s3_endpoint(_env("S3_ENDPOINT", "s3.fr-par.scw.cloud")),
        },
    )
    # Secret postgres par défaut (sans nom) : `ducklake:postgres:` le prend seul,
    # le mot de passe n'apparaît donc jamais dans la chaîne ATTACH.
    con.execute(
        "CREATE SECRET (TYPE postgres, HOST $host, PORT $port, DATABASE $database, "
        "USER $user, PASSWORD $password)",
        {
            "host": _env("DUCKLAKE_PG_HOST", "localhost"),
            "port": int(_env("DUCKLAKE_PG_PORT", "5432")),
            "database": _env("DUCKLAKE_PG_DATABASE", "ducklake_catalog"),
            "user": _env("DUCKLAKE_PG_USER"),
            "password": _env("DUCKLAKE_PG_PASSWORD"),
        },
    )
    con.execute(attach_sql(_env("DUCKLAKE_DATA_PATH"), read_only))
    return con


def attach_sql(data_path, read_only):
    """Requête ATTACH du lake."""
    data_path = data_path.rstrip("/") + "/"
    options = f"DATA_PATH '{data_path}'" + (", READ_ONLY" if read_only else "")
    return f"ATTACH 'ducklake:postgres:' AS {LAKE} ({options})"


if __name__ == "__main__":
    con = connect()
    snapshot = con.sql(f"SELECT max(snapshot_id) FROM ducklake_snapshots('{LAKE}')").fetchall()[0]
    tables = con.sql(f"SELECT table_name FROM duckdb_tables() WHERE database_name = '{LAKE}'")
    print(f"lake attaché, dernier snapshot : {snapshot[0] if snapshot else None}")
    print("tables :", [row[0] for row in tables.fetchall()])
