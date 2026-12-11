"""Ouverture des données : un schéma en mémoire par provider, avec ses vues de lecture.

Le lac ne publie ni ENUM, ni macro, ni vue : le modèle est rejoué en mémoire (types, macros,
tables vides), puis chaque schéma de provider pointe sur ses tables. Une table sans données
(provider jamais publié) est remplacée par la table vide du modèle.
"""

import logging
from pathlib import Path

import duckdb

from .amendements.adapter import VIEW as AMENDEMENTS
from .articles.adapter import VIEW as ARTICLES
from .core.config import Settings
from .core.database import quote
from .dossiers.adapter import VIEW as DOSSIERS
from .groupes_politiques.adapter import VIEW as GROUPES
from .organes.adapter import VIEW as ORGANES
from .personnes.adapter import VIEW as PERSONNES
from .textes.adapter import VIEW as TEXTES

# Modèle de la pipeline, copié tel quel dans l'image Docker.
MODEL_BLOCKS = Path(__file__).resolve().parents[3] / "pipeline/sql/20_model/legal"
# Provider de l'API -> schéma du lac.
PROVIDERS = {"clair": "dw_clair", "tricoteuses": "dw_canutes"}
# Tables du modèle lues par les routes.
TABLES = (
    "dossiers",
    "textes",
    "articles",
    "amendements",
    "organes",
    "groupes_politiques",
    "personnes",
    "mandats",
    "periodes_legislatives",
)
# Une vue par route : les jointures et libellés y sont faits une fois.
VIEWS = (DOSSIERS, TEXTES, ARTICLES, AMENDEMENTS, ORGANES, GROUPES, PERSONNES)

logger = logging.getLogger(__name__)


def columns(db: duckdb.DuckDBPyConnection, catalog: str, schema: str) -> dict[str, set[str]]:
    """Colonnes (en minuscules) des tables d'un schéma."""
    found: dict[str, set[str]] = {}
    rows = db.execute(
        "SELECT lower(table_name), lower(column_name) FROM duckdb_columns() "
        "WHERE database_name = $catalog AND schema_name = $schema",
        {"catalog": catalog, "schema": schema},
    ).fetchall()
    for table, column in rows:
        found.setdefault(table, set()).add(column)
    return found


def create_views(db: duckdb.DuckDBPyConnection, provider: str, source: str | None) -> None:
    """Schéma `memory.<provider>` sur les tables de `lake.<source>`.

    `clair` doit être complet ; un autre provider incomplet est servi vide pour la table en cause.
    """
    model = columns(db, "memory", "main")
    published = columns(db, "lake", source) if source else {}
    db.execute(f"CREATE SCHEMA memory.{provider}")
    for table in TABLES:
        missing = model[table] - published.get(table, set())
        origin = f"lake.{source}.{table}"
        if missing:
            if provider == "clair":
                raise RuntimeError(
                    f"{origin} absente ou sans les colonnes du modèle : republier avec "
                    "--full-refresh ; pour un lac antérieur aux colonnes code_*, supprimer le "
                    f"schéma lake.{source} puis recharger (pipeline/README.md)"
                )
            # Rien de publié : provider jamais chargé, ce n'est pas une anomalie.
            if published:
                logger.warning("%s absente ou différente du modèle : servie vide", origin)
            origin = f"memory.main.{table}"
        db.execute(f"CREATE VIEW memory.{provider}.{table} AS SELECT * FROM {origin}")
    db.execute(f"USE memory.{provider}")
    for view in VIEWS:
        db.execute(view)
    db.execute("USE memory.main")


def create_s3_secret(db: duckdb.DuckDBPyConnection, config: Settings) -> None:
    keys = {}
    if config.S3_ACCESS_KEY_ID and config.S3_SECRET_ACCESS_KEY:
        keys = {
            "key_id": config.S3_ACCESS_KEY_ID,
            "secret": config.S3_SECRET_ACCESS_KEY.get_secret_value(),
        }
    # Sans clés, le secret sert à la lecture anonyme, si les données ouvertes sont sur S3.
    # En mode fichier local, pas de secret : il imposerait `httpfs` au démarrage.
    on_s3 = str(config.DATA_PATH or config.DUCKLAKE_DATA_PATH).startswith("s3://")
    if not (keys or (on_s3 and (config.S3_ENDPOINT or config.S3_REGION))):
        return
    options = {
        **keys,
        "region": config.S3_REGION,
        # DuckDB attend l'hôte seul.
        "endpoint": (config.S3_ENDPOINT or "").split("://", 1)[-1].rstrip("/"),
        # Les stockages compatibles S3 (Scaleway…) du lac demandent le style « path ».
        "url_style": None if config.DATA_PATH else "path",
    }
    options = {name: value for name, value in options.items() if value}
    values = "".join(f", {name.upper()} ${name}" for name in options)
    db.execute(f"CREATE SECRET (TYPE s3{values})", options)


def attach_lake(db: duckdb.DuckDBPyConnection, config: Settings) -> None:
    """Catalogue DuckLake en lecture seule, sous le nom `lake`."""
    if config.DUCKLAKE_CATALOG == "ducklake:postgres:":
        password = config.DUCKLAKE_PG_PASSWORD
        options = {
            "host": config.DUCKLAKE_PG_HOST,
            "port": config.DUCKLAKE_PG_PORT,
            "database": config.DUCKLAKE_PG_DATABASE,
            "user": config.DUCKLAKE_PG_USER,
            "password": password.get_secret_value() if password else None,
        }
        # Secret postgres sans nom : le mot de passe reste hors de la chaîne ATTACH.
        options = {name: value for name, value in options.items() if value}
        values = ", ".join(f"{name.upper()} ${name}" for name in options)
        db.execute(f"CREATE SECRET (TYPE postgres, {values})", options)
    data_path = str(config.DUCKLAKE_DATA_PATH).rstrip("/") + "/"
    db.execute(
        f"ATTACH {quote(config.DUCKLAKE_CATALOG)} AS lake (DATA_PATH {quote(data_path)}, READ_ONLY)"
    )


def open_database(config: Settings) -> duckdb.DuckDBPyConnection:
    """Attache DATA_PATH (fichier local) ou le lac, puis crée les vues des providers."""
    if not (config.DATA_PATH or config.DUCKLAKE_DATA_PATH):
        raise ValueError("DATA_PATH et DUCKLAKE_DATA_PATH non définis")
    connection = duckdb.connect()
    try:
        create_s3_secret(connection, config)
        if config.DATA_PATH:
            connection.execute(f"ATTACH {quote(config.DATA_PATH)} AS lake (READ_ONLY)")
            # Un fichier ne porte que CLAIR.
            sources = {"clair": "main", "tricoteuses": None}
        else:
            attach_lake(connection, config)
            sources = PROVIDERS
        for block in sorted(MODEL_BLOCKS.glob("[0-9][0-9]_*.sql")):
            connection.execute(block.read_text())
        for provider, source in sources.items():
            create_views(connection, provider, source)
        # Plus aucun réglage modifiable par une requête après l'ouverture.
        connection.execute("SET lock_configuration = true")
    except BaseException:
        connection.close()
        raise
    return connection
