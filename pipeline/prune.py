"""Ne garde que le dernier lot public d'une source (celui de latest.json).

Usage : uv run pipeline/prune.py [--dry-run] <source>
Les manifests/ sont conservés : ils tracent chaque version publiée.
"""

import argparse
import os
import re
import shutil
import subprocess

import duckdb

LOT = re.compile(r"/lots/(\d{8}T\d{6}Z-\d+-\d+)/[^/]+$")


def old_lots(con: duckdb.DuckDBPyConnection, root: str) -> list[str]:
    """Lots strictement plus anciens que le dernier publié ; sans latest.json : erreur.

    Un lot en cours d'écriture, plus récent, n'est donc jamais touché.
    """
    row = con.execute(
        "SELECT run_id FROM read_json($path, columns = {run_id: 'VARCHAR'})",
        {"path": f"{root}/latest.json"},
    ).fetchone()
    if row is None:
        raise RuntimeError(f"{root}/latest.json vide")
    latest = row[0]
    files = con.execute("SELECT file FROM glob($path)", {"path": f"{root}/lots/*/*"}).fetchall()
    lots = {match[1] for (file,) in files if (match := LOT.search(file))}
    return sorted(lot for lot in lots if lot < latest)


def remove(path: str) -> None:
    if not path.startswith("s3://"):
        shutil.rmtree(path)
        return
    # DuckDB ne sait pas supprimer sur S3 : AWS CLI nécessaire.
    if not shutil.which("aws"):
        raise RuntimeError(f"AWS CLI absente, lot non supprimé : {path}")
    env = os.environ.copy()
    for ours, theirs in (
        ("S3_ACCESS_KEY_ID", "AWS_ACCESS_KEY_ID"),
        ("S3_ACCESS_SECRET_KEY", "AWS_SECRET_ACCESS_KEY"),
        ("S3_REGION", "AWS_DEFAULT_REGION"),
    ):
        if env.get(ours):
            env[theirs] = env[ours]
    command = ["aws", "s3", "rm", path, "--recursive", "--only-show-errors"]
    if endpoint := env.get("S3_ENDPOINT"):
        command += ["--endpoint-url", endpoint if "://" in endpoint else f"https://{endpoint}"]
    subprocess.run(command, env=env, check=True)


def prune(
    con: duckdb.DuckDBPyConnection, public_path: str, source: str, dry_run: bool = False
) -> None:
    root = f"{public_path.rstrip('/')}/{source}"
    for lot in old_lots(con, root):
        if dry_run:
            print(f"à supprimer : {root}/lots/{lot}")
        else:
            remove(f"{root}/lots/{lot}")


if __name__ == "__main__":
    from run import PIPELINE, SOURCES, connect, load_env_file

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=SOURCES)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    load_env_file()
    os.chdir(PIPELINE)
    with connect() as connection:
        if os.environ["DW_PUBLIC_PATH"].startswith("s3://"):
            connection.execute("INSTALL httpfs; LOAD httpfs")
        prune(connection, os.environ["DW_PUBLIC_PATH"], args.source, args.dry_run)
