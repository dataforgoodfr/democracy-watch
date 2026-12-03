"""Exécuteur DuckDB des adaptateurs SQL et contrôles qualité SQL de la pipeline.

Principe d'exécution :
1. Ouvre une base DuckDB temporaire en mémoire (`:memory:`) pour ne rien écrire sur la source.
2. Attache la source (extrait DuckDB local ou Postgres live) en lecture seule (`READ_ONLY`),
   puis expose automatiquement toutes ses tables via des vues locales.
3. Exécute les scripts adaptateurs SQL (`pipeline/sql/adapters/<source>/*.sql`) qui construisent
   les tables du modèle interne dans la session en mémoire.
4. Exécute les scripts SQL de contrôle (`pipeline/sql/checks/<source>/*.sql`) et remonte l'ensemble
   des succès/échecs dans un même rapport avant de sortir en erreur si au moins un test échoue.

Exemples (le mode est déduit automatiquement de la source s'il est omis) :
    uv run python -m pipeline.run_checks --source tricoteuses \\
        --duckdb-path chemin/extrait_canutes.duckdb
    uv run python -m pipeline.run_checks --source clair --duckdb-path chemin/extrait_clair.duckdb
    uv run python -m pipeline.run_checks --source tricoteuses --postgres-dsn "$CANUTES_POSTGRES_DSN"
    uv run python -m pipeline.run_checks --source clair --postgres-dsn "$CLAIR_POSTGRES_DSN"
"""

from __future__ import annotations

import argparse
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import duckdb

# Répertoire SQL par défaut (`pipeline/sql`), contenant `adapters/<source>/` et `checks/<source>/`.
DEFAULT_SQL_DIR = Path(__file__).resolve().parent / "sql"
# Schémas système à ne pas ré-exposer sous forme de vues locales :
# `main` y figure aussi car `memory.main` reçoit les tables créées par les adaptateurs
# (un éventuel schéma `src.main` est rendu accessible autrement via `search_path`).
SYSTEM_SCHEMAS = ("main", "pg_catalog", "information_schema", "pg_toast")
# `extract` : extrait DuckDB figé (+ tests `*_extract.sql`) ; `live` : base vivante.
Mode = Literal["extract", "live"]


@dataclass(frozen=True)
class CheckResult:
    """Résultat de l'exécution d'un fichier de contrôle SQL."""

    name: str
    passed: bool
    message: str
    duration_s: float


# ---------------------------------------------------------------------------
# 1. Utilitaires SQL
# ---------------------------------------------------------------------------


def _escape_sql_literal(value: str) -> str:
    """Échappe les apostrophes pour un littéral SQL DuckDB (DDL sans paramètres `?`)."""
    return value.replace("'", "''")


def _quote_ident(name: str) -> str:
    """Protège un identifiant SQL DuckDB avec des guillemets doubles."""
    return '"' + name.replace('"', '""') + '"'


# ---------------------------------------------------------------------------
# 2. Sélection du mode et des scripts SQL
# ---------------------------------------------------------------------------


def resolve_mode(
    mode: Mode | None,
    *,
    duckdb_path: Path | None = None,
    postgres_dsn: str | None = None,
) -> Mode:
    """Détermine le mode par défaut selon la source (extract pour DuckDB, live pour Postgres)."""
    if mode is not None:
        return mode
    if duckdb_path is not None and postgres_dsn is None:
        return "extract"
    return "live"


def discover_sql_files(sql_dir: Path, source: str, mode: Mode) -> tuple[list[Path], list[Path]]:
    """Découvre les scripts SQL d'adaptateurs et de contrôles pour une source."""
    # `sorted()` fixe l'ordre d'exécution alphabétique des scripts.
    adapters = sorted((sql_dir / "adapters" / source).glob("*.sql"))
    all_checks = sorted((sql_dir / "checks" / source).glob("*.sql"))

    # Les fichiers `*_extract.sql` testent des UID et états figés de l'extrait DuckDB de
    # référence : on les garde en mode `extract`, mais on les exclut en mode `live` où
    # les dossiers parlementaires évoluent chaque jour.
    checks = (
        [p for p in all_checks if not p.name.endswith("_extract.sql")]
        if mode == "live"
        else all_checks
    )

    # On échoue explicitement si un dossier est vide pour éviter une CI faussement verte.
    if not adapters:
        raise FileNotFoundError(f"Aucun adaptateur SQL dans {sql_dir / 'adapters' / source}.")
    if not checks:
        raise FileNotFoundError(
            f"Aucun contrôle SQL dans {sql_dir / 'checks' / source} (mode={mode})."
        )
    return adapters, checks


# ---------------------------------------------------------------------------
# 3. Attachement de la source en lecture seule
# ---------------------------------------------------------------------------


def attach_source(
    con: duckdb.DuckDBPyConnection,
    *,
    duckdb_path: Path | None = None,
    postgres_dsn: str | None = None,
) -> None:
    """Attache la source en lecture seule et expose ses tables via des vues locales."""
    # Exactement une source doit être fournie (ni zéro, ni les deux).
    if (duckdb_path is None) == (postgres_dsn is None):
        raise ValueError("Fournir exactement une source : --duckdb-path ou --postgres-dsn.")

    if duckdb_path is not None:
        if not duckdb_path.is_file():
            raise FileNotFoundError(f"Fichier DuckDB introuvable : {duckdb_path}")
        # DuckDB n'accepte pas les paramètres `?` dans ATTACH : on échappe donc la chaîne.
        con.execute(f"ATTACH '{_escape_sql_literal(str(duckdb_path))}' AS src (READ_ONLY)")
    else:
        assert postgres_dsn is not None
        # Charge à la volée l'extension Postgres de DuckDB en lecture seule.
        con.execute("INSTALL postgres; LOAD postgres;")
        con.execute(
            f"ATTACH '{_escape_sql_literal(postgres_dsn)}' AS src (TYPE postgres, READ_ONLY)"
        )

    # Découverte dynamique des schémas, tables et vues attachés : évite tout nom de table
    # ou colonne source codé en dur dans Python (tout reste isolé dans les adaptateurs SQL).
    excluded = ", ".join(f"'{s}'" for s in SYSTEM_SCHEMAS)
    tables = con.execute(
        f"SELECT table_schema, table_name FROM information_schema.tables "
        f"WHERE table_catalog = 'src' AND table_schema NOT IN ({excluded}) "
        f"ORDER BY table_schema, table_name"
    ).fetchall()
    schemas: set[str] = set()
    for schema_name, table_name in tables:
        schema_str = str(schema_name)
        schemas.add(schema_str)
        schema_id, table_id = _quote_ident(schema_str), _quote_ident(str(table_name))
        # Expose chaque table/vue distante via `<schema>.<table>` (sans préfixe `src.`)
        # afin que les adaptateurs fonctionnent à l'identique sur DuckDB et Postgres.
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_id}")
        con.execute(
            f"CREATE VIEW {schema_id}.{table_id} AS SELECT * FROM src.{schema_id}.{table_id}"
        )

    # `search_path` résout les noms de tables non qualifiés (`FROM ma_table`).
    # `memory.main` reste en tête : ainsi, `CREATE OR REPLACE TABLE x` crée une table
    # en mémoire sans entrer en conflit avec une vue du même nom (qui ferait échouer DuckDB).
    search_path = ["memory.main"]
    if "public" in schemas:
        # Sur Postgres (ex. CLAIR), les tables résident souvent dans le schéma `public`.
        search_path.append("memory.public")
    if duckdb_path is not None:
        # Un extrait DuckDB peut aussi stocker ses tables dans son schéma par défaut `main`.
        search_path.append("src.main")
    if len(search_path) > 1:
        con.execute(f"SET search_path = '{','.join(search_path)}'")


# ---------------------------------------------------------------------------
# 4. Exécution de la pipeline
# ---------------------------------------------------------------------------


def run_pipeline_checks(
    *,
    duckdb_path: Path | None = None,
    postgres_dsn: str | None = None,
    source: str = "tricoteuses",
    mode: Mode | None = None,
    sql_dir: Path = DEFAULT_SQL_DIR,
) -> list[CheckResult]:
    """Exécute les adaptateurs puis les contrôles SQL dans une session DuckDB en mémoire."""
    effective_mode = resolve_mode(mode, duckdb_path=duckdb_path, postgres_dsn=postgres_dsn)
    adapters, checks = discover_sql_files(sql_dir, source, effective_mode)
    results: list[CheckResult] = []

    # Session éphémère en RAM : toutes les tables produites disparaissent en fin d'exécution.
    with duckdb.connect(":memory:") as con:
        attach_source(con, duckdb_path=duckdb_path, postgres_dsn=postgres_dsn)

        # Étape 1 : construire les tables cibles via les adaptateurs SQL.
        # Un échec ici interrompt la suite, car les contrôles dépendent de ces tables.
        for adapter_path in adapters:
            t0 = time.monotonic()
            try:
                con.execute(adapter_path.read_text(encoding="utf-8"))
            except duckdb.Error as exc:
                raise duckdb.Error(f"[ADAPTER] {adapter_path.name}: {exc}") from exc
            print(f"[ADAPTER] {adapter_path.name} ({time.monotonic() - t0:.2f}s)")

        # Étape 2 : exécuter chaque fichier de contrôle. Contrairement à l'étape 1, un échec
        # (`SELECT error(...)`) est enregistré et l'on continue pour tout afficher d'un coup.
        for check_path in checks:
            t0 = time.monotonic()
            try:
                rows = con.execute(check_path.read_text(encoding="utf-8")).fetchall()
                dt = time.monotonic() - t0
                # Convention des scripts SQL : la dernière requête renvoie `SELECT 'PASS: ...'`.
                msg = str(rows[-1][0]) if rows and rows[-1] else "PASS"
                results.append(CheckResult(check_path.name, True, msg, dt))
                print(f"[PASS] {check_path.name} ({dt:.2f}s): {msg}")
            except duckdb.Error as exc:
                dt = time.monotonic() - t0
                msg = str(exc).strip()
                results.append(CheckResult(check_path.name, False, msg, dt))
                print(f"[FAIL] {check_path.name} ({dt:.2f}s): {msg}")

    return results


# ---------------------------------------------------------------------------
# 5. Interface ligne de commande (CLI)
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> None:
    """Point d'entrée CLI pour lancer les contrôles qualité SQL."""
    parser = argparse.ArgumentParser(description="Exécute les contrôles SQL DuckDB de la pipeline.")
    parser.add_argument(
        "--source",
        default="tricoteuses",
        help=(
            "Sous-dossier source dans adapters/ et checks/ "
            "(ex. tricoteuses, clair ; défaut : tricoteuses)"
        ),
    )
    parser.add_argument(
        "--mode",
        choices=["extract", "live"],
        default=None,
        help="Jeu de contrôles (défaut : extract avec --duckdb-path, live avec --postgres-dsn)",
    )
    parser.add_argument(
        "--duckdb-path",
        type=Path,
        default=None,
        help="Chemin vers un extrait DuckDB local (ou variable PIPELINE_DUCKDB_PATH)",
    )
    parser.add_argument(
        "--postgres-dsn",
        default=None,
        help="Chaîne de connexion Postgres en lecture seule (ou variable PIPELINE_POSTGRES_DSN)",
    )
    parser.add_argument(
        "--sql-dir",
        type=Path,
        default=DEFAULT_SQL_DIR,
        help="Répertoire racine contenant adapters/ et checks/",
    )
    args = parser.parse_args(argv)

    # Repli sur les variables d'environnement uniquement si aucune source n'est passée en CLI
    # (évite un conflit « deux sources » lorsqu'une variable env opposée est déjà exportée).
    duckdb_path = args.duckdb_path
    postgres_dsn = args.postgres_dsn
    if duckdb_path is None and postgres_dsn is None:
        env_duckdb = os.environ.get("PIPELINE_DUCKDB_PATH") or None
        duckdb_path = Path(env_duckdb) if env_duckdb else None
        postgres_dsn = os.environ.get("PIPELINE_POSTGRES_DSN") or None

    effective_mode = resolve_mode(args.mode, duckdb_path=duckdb_path, postgres_dsn=postgres_dsn)
    try:
        results = run_pipeline_checks(
            duckdb_path=duckdb_path,
            postgres_dsn=postgres_dsn,
            source=args.source,
            mode=effective_mode,
            sql_dir=args.sql_dir,
        )
    except (ValueError, FileNotFoundError, duckdb.Error) as exc:
        # Affiche un message lisible sans traceback Python et sort en erreur.
        raise SystemExit(str(exc)) from None

    passed = sum(1 for r in results if r.passed)
    print(f"{passed}/{len(results)} checks passed (mode={effective_mode}, source={args.source})")
    if passed != len(results):
        # Code de retour non nul pour faire échouer le job CI en cas de contrôle ko.
        raise SystemExit(1)


if __name__ == "__main__":
    main()
