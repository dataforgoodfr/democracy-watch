"""Copie la base CLAIR (PostgreSQL, lue seule) dans le schéma `clair_pg` du lac.

Usage :
  uv run python -m pipeline.upload_clair_pg --dry-run DOSSIER   # catalogue fichier local
  uv run --env-file .env python -m pipeline.upload_clair_pg     # lac configuré (DUCKLAKE_*, S3_*)

La source suit les défauts libpq (~/.pgpass compris) et la chaîne `--source` ; les variables
PG* de l'environnement (base de l'API) sont ignorées. Seules les tables et colonnes du
contrat de l'adaptateur sont copiées.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import duckdb

from pipeline.commit.ducklake.lake import attach

PIPELINE = Path(__file__).resolve().parent
CONTRACT = PIPELINE / "sql/30_adapters/clair/clair_pg_contract.json"
SCHEMA = "clair_pg"
COMPRESSION = "zstd"


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def check_source(con: duckdb.DuckDBPyConnection, contract: dict) -> list[str]:
    """Écarts de type entre la source et le contrat ; échoue si une colonne manque."""
    types = {
        (table.lower(), column.lower()): data_type
        for table, column, data_type in con.execute(
            "SELECT table_name, column_name, data_type FROM duckdb_columns() "
            "WHERE database_name = 'source' AND schema_name = 'public'"
        ).fetchall()
    }
    missing, mismatches = [], []
    for table, columns in contract.items():
        for column, expected in columns.items():
            actual = types.get((table.lower(), column.lower()))
            if actual is None:
                missing.append(f"{table}.{column}")
            elif actual.upper() != expected.upper():
                mismatches.append(f"{table}.{column} : source {actual}, contrat {expected}")
    if missing:
        raise RuntimeError(f"absent de la source : {', '.join(missing)}")
    return mismatches


def upload(con: duckdb.DuckDBPyConnection, contract: dict, replace: bool) -> dict[str, int]:
    """Écrit `lake.clair_pg` en une transaction (un snapshot) ; renvoie les lignes par table."""
    present = {
        name.lower()
        for (name,) in con.execute(
            "SELECT table_name FROM duckdb_tables() "
            "WHERE database_name = 'lake' AND schema_name = ?",
            [SCHEMA],
        ).fetchall()
    }
    if not replace and (existing := [t for t in contract if t.lower() in present]):
        raise RuntimeError(
            f"lake.{SCHEMA} contient déjà {', '.join(existing)} : relancer avec --replace"
        )
    # Après le refus : `set_option` écrit dans le catalogue.
    con.execute(f"CALL lake.set_option('parquet_compression', '{COMPRESSION}')")
    rows = {}
    con.begin()
    con.execute(f"CREATE SCHEMA IF NOT EXISTS lake.{SCHEMA}")
    for table, columns in contract.items():
        select = ", ".join(
            f"CAST({quote_ident(c)} AS {t}) AS {quote_ident(c)}" for c, t in columns.items()
        )
        target = f"lake.{SCHEMA}.{quote_ident(table)}"
        con.execute(
            f"CREATE OR REPLACE TABLE {target} AS "
            f"SELECT {select} FROM source.public.{quote_ident(table)}"
        )
        rows[table] = con.execute(f"SELECT count(*) FROM {target}").fetchall()[0][0]
        print(f"  {table} : {rows[table]} lignes", flush=True)
    con.commit()
    return rows


def report(con: duckdb.DuckDBPyConnection, schema: str) -> bool:
    """Lignes, fichiers, octets et codecs par table ; False si un Parquet n'est pas en zstd.

    Une petite table (10 lignes au plus) reste dans le catalogue, sans fichier Parquet.
    """
    tables = con.execute(
        "SELECT table_name FROM duckdb_tables() "
        "WHERE database_name = 'lake' AND schema_name = ? ORDER BY table_name",
        [schema],
    ).fetchall()
    total, compressed = 0, True
    print(f"lake.{schema} (table, lignes, fichiers, octets, codecs) :")
    for (table,) in tables:
        count = con.execute(f"SELECT count(*) FROM lake.{schema}.{quote_ident(table)}")
        rows = count.fetchall()[0][0]
        files = con.execute(
            "SELECT data_file, data_file_size_bytes "
            "FROM ducklake_list_files('lake', $table, schema => $schema)",
            {"table": table, "schema": schema},
        ).fetchall()
        codecs = []
        if files:
            codecs = [
                codec
                for (codec,) in con.execute(
                    "SELECT DISTINCT compression FROM parquet_metadata($files)",
                    {"files": [path for path, _ in files]},
                ).fetchall()
            ]
        size = sum(bytes_ for _, bytes_ in files)
        total += size
        compressed &= all(c.lower() == COMPRESSION for c in codecs)
        print(f"  {table} {rows} {len(files)} {size} {','.join(codecs) or '-'}")
    print(f"  total : {total} octets")
    return compressed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default="dbname=clair", help="chaîne libpq, sans mot de passe")
    parser.add_argument(
        "--dry-run",
        metavar="DOSSIER",
        type=Path,
        help="catalogue et données locaux dans DOSSIER, puis chargement clair complet",
    )
    parser.add_argument("--replace", action="store_true", help="remplacer les tables existantes")
    args = parser.parse_args()

    if args.dry_run:
        root = args.dry_run.resolve()
        root.mkdir(parents=True, exist_ok=True)
        # Écrase toute destination réelle ; S3 vide : run.py ne la reprend pas de son .env.
        os.environ.update(
            DUCKLAKE_CATALOG=f"ducklake:{root}/catalog.ducklake",
            DUCKLAKE_DATA_PATH=f"{root}/data/",
            DW_PUBLIC_PATH=f"{root}/public",
            S3_ACCESS_KEY_ID="",
        )
    for name in ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD"):
        os.environ.pop(name, None)

    contract = json.loads(CONTRACT.read_text())
    with duckdb.connect() as con:
        con.execute("INSTALL postgres; LOAD postgres")
        # Avant attach() : le secret postgres du catalogue ne s'applique pas à la source.
        source = args.source.replace("'", "''")
        con.execute(f"ATTACH '{source}' AS source (TYPE postgres, READ_ONLY)")
        for mismatch in check_source(con, contract):
            print(f"type converti : {mismatch}")
        attach(con, read_only=False)
        upload(con, contract, replace=args.replace or bool(args.dry_run))
        compressed = report(con, SCHEMA)

    if args.dry_run:
        # Sous-processus : run.py ouvre le catalogue fichier à son tour.
        code = subprocess.run([sys.executable, str(PIPELINE / "run.py"), "clair"]).returncode
        if code:
            print(f"échec de run.py clair (code {code})", file=sys.stderr)
            return code
        with duckdb.connect() as con:
            attach(con)
            compressed &= report(con, "dw_clair")
    if not compressed:
        print(f"échec : des fichiers Parquet ne sont pas en {COMPRESSION}", file=sys.stderr)
    return 0 if compressed else 1


if __name__ == "__main__":
    sys.exit(main())
