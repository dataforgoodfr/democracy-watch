"""Charge les sources dans DuckLake puis exporte les données publiques.

Usage : uv run pipeline/run.py [--no-publish] [--tables a,b] [--full-refresh] [source...]
(modes de publication : voir pipeline/README.md)
"""

import argparse
import os
import secrets
import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import duckdb
from compile import BUILD, blocks, compiled_sql
from prune import prune

PIPELINE = Path(__file__).resolve().parent
SQL = PIPELINE / "sql"
# Source (publiée dans `lake.dw_<source>`) -> dossier de son adaptateur dans sql/30_adapters/.
SOURCES = {"canutes": "tricoteuses", "clair": "clair"}
# Sources dont l'adaptateur lit le lac (schéma `lake.<source>_pg`) au lieu de fichiers.
LAKE_SOURCES = {"clair"}
# Option du secret DuckDB -> variable d'environnement (mêmes noms que l'API et lake.py).
S3_VARS = {
    "key_id": "S3_ACCESS_KEY_ID",
    "secret": "S3_ACCESS_SECRET_KEY",  # nom de variable # pragma: allowlist secret
    "region": "S3_REGION",
    "endpoint": "S3_ENDPOINT",
    "url_style": "S3_URL_STYLE",
}
# Colonnes propres au chargement : un écart sur elles seules ne réécrit pas la ligne.
TECHNICAL_COLUMNS = {"created_at", "updated_at", "import_id"}


def load_env_file() -> None:
    """Lit pipeline/.env s'il existe ; l'environnement existant gagne."""
    env_file = PIPELINE / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        name, separator, value = line.strip().partition("=")
        if separator and not name.startswith("#"):
            os.environ.setdefault(name, value.strip().strip("'\""))


def quote(value: str) -> str:
    """Littéral SQL, pour les instructions sans paramètres (ATTACH)."""
    return "'" + value.replace("'", "''") + "'"


def set_variable(con: duckdb.DuckDBPyConnection, name: str, value: str | None) -> None:
    con.execute(f"SET VARIABLE {name} = $value", {"value": value or None})


def run_file(con: duckdb.DuckDBPyConnection, path: Path, source: str) -> None:
    con.execute(path.read_text().replace("{source}", source))


def run_blocks(con: duckdb.DuckDBPyConnection, folder: Path, source: str, build: Path) -> bool:
    """Compile les blocs `NN_*.sql` du dossier et exécute le fichier compilé.

    Renvoie False (rien d'exécuté) si le dossier n'a aucun bloc.
    """
    if not blocks(folder):
        return False
    run_file(con, compiled_sql(folder, build), source)
    return True


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def render(template: Path, **values: str) -> str:
    """Rend un modèle `.tmpl` : remplace chaque `{nom}` par sa valeur."""
    text = template.read_text()
    for name, value in values.items():
        text = text.replace("{" + name + "}", value)
    return text


def table_template_values(
    columns: list[tuple[str, str]], key: list[str], source: str, table: str
) -> dict[str, str]:
    """Valeurs des modèles de publication pour une table (colonnes `(nom, type)`).

    Le lac n'a pas d'ENUM : ces colonnes sont converties en VARCHAR. La condition
    `changed` compare toutes les colonnes hors clé, sauf celles du chargement
    (`TECHNICAL_COLUMNS`) : une valeur dérivée peut changer sans que la ligne
    source change.
    """
    names = [name for name, _ in columns]
    select = ", ".join(
        f"{quote_ident(n)}::VARCHAR AS {quote_ident(n)}"
        if t.startswith("ENUM(")
        else quote_ident(n)
        for n, t in columns
    )
    # Les identifiants DuckDB ne sont pas sensibles à la casse : comparaison en minuscules.
    compared = [n for n in names if n not in key and n.lower() not in TECHNICAL_COLUMNS]
    changed = (
        " OR ".join(f"d.{quote_ident(n)} IS DISTINCT FROM s.{quote_ident(n)}" for n in compared)
        or "false"
    )
    return {
        "source": source,
        "table": table,
        "key": ", ".join(quote_ident(k) for k in key),
        "columns": select,
        "changed": changed,
    }


def model_tables(con: duckdb.DuckDBPyConnection, source: str) -> dict[str, dict]:
    """Tables du modèle présentes dans staging.<source> : colonnes et clé primaire."""
    tables = {}
    for (table,) in con.execute(
        "SELECT table_name FROM duckdb_tables() "
        "WHERE database_name = 'staging' AND schema_name = ? AND table_name <> 'checks' "
        "ORDER BY table_name",
        [source],
    ).fetchall():
        columns = con.execute(
            "SELECT column_name, data_type FROM duckdb_columns() "
            "WHERE database_name = 'staging' AND schema_name = ? AND table_name = ? "
            "ORDER BY column_index",
            [source, table],
        ).fetchall()
        key = con.execute(
            "SELECT constraint_column_names FROM duckdb_constraints() "
            "WHERE database_name = 'staging' AND schema_name = ? AND table_name = ? "
            "AND constraint_type = 'PRIMARY KEY'",
            [source, table],
        ).fetchone()
        if not key:
            raise RuntimeError(f"table {table} sans clé primaire : publication impossible")
        tables[table] = {"columns": columns, "key": list(key[0])}
    return tables


def connect() -> duckdb.DuckDBPyConnection:
    """Connexion en mémoire, avec les extensions et le secret S3 s'il est configuré."""
    con = duckdb.connect()
    con.execute((SQL / "10_session/session.sql").read_text())
    if os.environ.get("S3_ACCESS_KEY_ID"):
        values = {name: os.environ.get(variable) for name, variable in S3_VARS.items()}
        # DuckDB attend l'hôte seul.
        values["endpoint"] = (values["endpoint"] or "").split("://", 1)[-1].rstrip("/")
        for name, value in values.items():
            set_variable(con, f"dw_s3_{name}", value)
        con.execute((SQL / "10_session/s3_secret.sql").read_text())
    return con


def require_env(name: str) -> str:
    if value := os.environ.get(name):
        return value
    raise RuntimeError(f"variable d'environnement {name} manquante (voir pipeline/.env.example)")


def lake_catalog() -> str:
    if catalog := os.environ.get("DUCKLAKE_CATALOG"):
        return catalog
    # Connexion passée par les variables libpq : aucun secret dans le SQL.
    os.environ["PGHOST"] = require_env("DUCKLAKE_PG_HOST")
    os.environ["PGDATABASE"] = require_env("DUCKLAKE_PG_DATABASE")
    for name in ("PORT", "USER", "PASSWORD"):
        if value := os.environ.get(f"DUCKLAKE_PG_{name}"):
            os.environ[f"PG{name}"] = value
    return "ducklake:postgres:"


def lake_columns(con: duckdb.DuckDBPyConnection, source: str) -> dict[str, list[str]]:
    """Colonnes des tables publiées dans lake.dw_<source>."""
    columns: dict[str, list[str]] = {}
    for table, column in con.execute(
        "SELECT table_name, column_name FROM duckdb_columns() "
        "WHERE database_name = 'lake' AND schema_name = ? ORDER BY table_name, column_index",
        [f"dw_{source}"],
    ).fetchall():
        columns.setdefault(table, []).append(column)
    return columns


def check_drift(con: duckdb.DuckDBPyConnection, source: str, table: str, select: str) -> None:
    """Refuse la fusion si la table du lac n'a plus les colonnes (noms, types) du modèle."""
    expected = con.execute(f"DESCRIBE SELECT {select} FROM staging.{source}.{table}").fetchall()
    actual = con.execute(f"DESCRIBE lake.dw_{source}.{table}").fetchall()
    old = {row[0]: row[1] for row in actual}
    new = {row[0]: row[1] for row in expected}
    if old != new:
        changed = sorted(name for name in old.keys() | new.keys() if old.get(name) != new.get(name))
        raise RuntimeError(
            f"lake.dw_{source}.{table} ne correspond plus au modèle "
            f"(colonnes : {', '.join(changed)}) : relancer avec --full-refresh"
        )


def check_tables(tables: list[str], model: dict[str, dict]) -> list[str]:
    """Noms de `tables` tels que dans le modèle, sans tenir compte de la casse."""
    names = {name.lower(): name for name in model}
    if unknown := [t for t in tables if t.lower() not in names]:
        raise ValueError(f"table(s) inconnue(s) du modèle : {', '.join(unknown)}")
    return [names[t.lower()] for t in tables]


def publish_tables(
    con: duckdb.DuckDBPyConnection,
    source: str,
    model: dict[str, dict],
    tables: list[str],
    full_refresh: bool,
) -> None:
    """Publie `tables` de staging dans le lac, puis les contrôles.

    La transaction est à la charge de l'appelant.

    Fusion (modèle `merge.sql.tmpl`) par défaut, remplacement complet (`replace.sql.tmpl`)
    avec `full_refresh`.
    """
    tables = check_tables(tables, model)
    published = lake_columns(con, source)
    template = (
        SQL / "50_commit/10_ducklake" / ("replace.sql.tmpl" if full_refresh else "merge.sql.tmpl")
    )
    for table in tables:
        info = model[table]
        values = table_template_values(info["columns"], info["key"], source, table)
        if not full_refresh and table in published:
            check_drift(con, source, table, values["columns"])
        con.execute(render(template, **values))
    run_file(con, SQL / "50_commit/10_ducklake/checks.sql", source)


def export_public(con: duckdb.DuckDBPyConnection, source: str, model: dict[str, dict]) -> None:
    """Exporte en Parquet les tables du modèle publiées et `checks`, avec le manifeste.

    Une table du lac absente du modèle (orpheline) n'est pas exportée.
    """
    columns = lake_columns(con, source)
    published = [t for t in columns if t in model or t == "checks"]
    template = SQL / "50_commit/20_public/table.sql.tmpl"
    exports = []
    for table in published:
        key = model[table]["key"] if table in model else ["run_id", "check_name"]
        # Table non republiée dont la clé a changé : tri sur toutes les colonnes.
        present = {c.lower() for c in columns[table]}
        usable = all(k.lower() in present for k in key)
        order = ", ".join(quote_ident(k) for k in key) if usable else "ALL"
        exports.append(render(template, source=source, table=table, order=order))
    con.execute("SET VARIABLE dw_tables = $tables", {"tables": published})
    text = (SQL / "50_commit/20_public/export.sql").read_text()
    con.execute(text.replace("{table_exports}", "\n".join(exports)).replace("{source}", source))


def load(
    source: str,
    run_id: str,
    publish: bool,
    tables: list[str] | None = None,
    full_refresh: bool = False,
) -> None:
    """Un chargement complet d'une source ; la base de staging reste en cas d'échec."""
    reads_lake = source in LAKE_SOURCES
    source_path = "" if reads_lake else require_env(f"DW_SOURCE_{source.upper()}_PATH")
    staging = PIPELINE / ".staging" / f"{source}_{run_id}.duckdb"
    # Sans publication : lac jetable, sauf si l'adaptateur lit le lac (alors le lac
    # configuré est attaché en lecture seule).
    options = ""
    if publish or reads_lake:
        catalog, data_path = lake_catalog(), require_env("DUCKLAKE_DATA_PATH")
        options = "" if publish else ", READ_ONLY"
    else:
        catalog, data_path = f"ducklake:{staging}.lake", f"{staging}.data"
    if publish:
        public_path = require_env("DW_PUBLIC_PATH")

    BUILD.mkdir(exist_ok=True)
    build = Path(tempfile.mkdtemp(prefix="run_", dir=BUILD))
    try:
        with connect() as con:
            if "postgres:" in catalog:
                con.execute("INSTALL postgres; LOAD postgres")
            if any(p.startswith("s3://") for p in (source_path, data_path)):
                con.execute("INSTALL httpfs; LOAD httpfs")
            con.execute(f"ATTACH {quote(catalog)} AS lake (DATA_PATH {quote(data_path)}{options})")
            if publish:
                # Réglage enregistré dans le catalogue : vaut aussi pour les compactions.
                con.execute("CALL lake.set_option('parquet_compression', 'zstd')")
            con.execute(f"ATTACH {quote(str(staging))} AS staging")
            con.execute(f"CREATE SCHEMA staging.{source}; USE staging.{source}")
            set_variable(con, "dw_source_path", source_path or None)
            set_variable(con, "dw_run_id", run_id)

            # 1. Modèle (fichier compilé de chaque dossier de blocs), 2. adaptateur,
            # 3. contrôles communs (non bloquants).
            for folder in sorted(p for p in (SQL / "20_model").iterdir() if p.is_dir()):
                run_blocks(con, folder, source, build)
            # Tables du modèle, relevées avant l'adaptateur (qui peut créer des tables de travail).
            model = model_tables(con, source)
            check_tables(tables or [], model)
            adapter = SQL / "30_adapters" / SOURCES[source]
            if not run_blocks(con, adapter, source, build):
                run_file(con, adapter / "stub.sql", source)
            con.execute("CREATE TABLE checks (check_name VARCHAR, anomaly_count BIGINT)")
            for path in sorted((SQL / "40_checks/common").glob("*.sql")):
                run_file(con, path, source)
            for name, count in con.execute("FROM checks").fetchall():
                print(f"AVERTISSEMENT {source} : {name} = {count}")

            if publish:
                # 4. Lac : une transaction, donc au plus un snapshot par chargement.
                con.begin()
                publish_tables(con, source, model, tables or list(model), full_refresh)
                con.commit()
                # 5. Export public. DuckDB ne crée pas les dossiers locaux.
                if "://" not in public_path:
                    for folder in (f"lots/{run_id}", "manifests"):
                        Path(public_path, source, folder).mkdir(parents=True, exist_ok=True)
                else:
                    con.execute("INSTALL httpfs; LOAD httpfs")
                set_variable(con, "dw_public_path", public_path)
                export_public(con, source, model)
    finally:
        shutil.rmtree(build, ignore_errors=True)

    for leftover in staging.parent.glob(f"{staging.name}*"):
        shutil.rmtree(leftover) if leftover.is_dir() else leftover.unlink()

    # Purge après publication : un échec ici n'annule pas le chargement.
    if publish:
        try:
            with connect() as con:
                if public_path.startswith("s3://"):
                    con.execute("INSTALL httpfs; LOAD httpfs")
                prune(con, public_path, source)
        except Exception as error:
            print(f"AVERTISSEMENT {source} : purge incomplète : {error}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="*", help=f"défaut : {' '.join(SOURCES)}")
    parser.add_argument(
        "--no-publish", action="store_true", help="ni écriture dans le lac ni export"
    )
    parser.add_argument(
        "--tables",
        help="tables du modèle à publier, séparées par des virgules (défaut : toutes)",
    )
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help="publication par remplacement complet des tables au lieu de la fusion",
    )
    args = parser.parse_args()
    tables = [t for t in (args.tables or "").split(",") if t] or None
    if unknown := [s for s in args.sources if s not in SOURCES]:
        parser.error(f"source inconnue : {', '.join(unknown)}")

    load_env_file()
    os.chdir(PIPELINE)  # les chemins relatifs partent du dossier pipeline/
    staging = PIPELINE / ".staging"
    staging.mkdir(exist_ok=True)
    (staging / ".gitignore").write_text("*\n")
    run_id = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{os.getpid()}-{secrets.randbelow(100000)}"

    failed = []
    for source in args.sources or SOURCES:
        print(f"== {source} (run {run_id})", flush=True)
        try:
            load(source, run_id, not args.no_publish, tables, args.full_refresh)
        except Exception as error:
            # L'échec d'une source n'arrête pas les autres.
            print(f"erreur {source} : {type(error).__name__}: {error}", file=sys.stderr)
            failed.append(source)
    if failed:
        print(f"échec : {' '.join(failed)} (staging conservé dans {staging})", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
