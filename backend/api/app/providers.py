"""Ouverture des données : un schéma en mémoire par provider, avec ses vues de lecture.

Le lac ne publie ni ENUM, ni macro, ni vue : le modèle est rejoué en mémoire (types, macros,
tables vides), puis chaque schéma de provider pointe sur ses tables. Une table sans données
(provider jamais publié) est remplacée par la table vide du modèle.

Un provider autre que `clair` est construit dans un schéma interne « <provider>_src », puis
exposé sous son nom : chaque table et chaque vue vide y est repliée sur celle de `clair`.
"""

import logging
from pathlib import Path

import duckdb

from .amendements.adapter import VIEW as AMENDEMENTS
from .articles.adapter import VIEW as ARTICLES
from .core.config import Settings
from .core.database import FALLBACK_PROVIDER, PROVIDERS, fetch_one, quote
from .dossiers.adapter import VIEW as DOSSIERS
from .groupes_politiques.adapter import VIEW as GROUPES
from .organes.adapter import VIEW as ORGANES
from .personnes.adapter import VIEW as PERSONNES
from .textes.adapter import VIEW as TEXTES

# Schéma du modèle, généré par `make model-types`.
MODEL_SCHEMA = Path(__file__).with_name("model_schema.sql")
# Adaptateurs temporaires brut -> modèle : temp_overlay_tricoteuses/<provider>/<table>.sql,
# utilisés quand le schéma du lac ne suit pas le modèle (ex. dw_canutes brut).
ADAPTERS = Path(__file__).with_name("temp_overlay_tricoteuses")
# Vues `memory.<schema>._id_<table>` : correspondance uid -> id entier entre tables brutes.
ID_MAPS = {
    "organes": "SELECT uid, row_number() OVER (ORDER BY uid)::INTEGER AS id "
    "FROM lake.{source}.organes",
    "dossiers": "SELECT uid, row_number() OVER (ORDER BY uid)::INTEGER AS id "
    "FROM lake.{source}.dossiers",
    "textes": "SELECT uid, row_number() OVER (ORDER BY uid)::INTEGER AS id "
    "FROM lake.{source}.textes",
    "personnes": "SELECT uid, row_number() OVER (ORDER BY uid)::INTEGER AS id "
    "FROM lake.{source}.personnes",
    "amendements": "SELECT uid, row_number() OVER (ORDER BY uid)::INTEGER AS id "
    "FROM lake.{source}.amendements",
    "articles": "SELECT document_uid, item_id, upper(numero) AS numero_norm, "
    "row_number() OVER (ORDER BY document_uid, item_id)::INTEGER AS id "
    "FROM lake.{source}.articles",
}
# Tables brutes lues par chaque adaptateur (en plus de la table elle-même).
ADAPTER_DEPS = {
    "dossiers": {"organes"},
    "textes": {"dossiers"},
    "articles": {"textes"},
    "groupes_politiques": {"organes"},
    "amendements": {"dossiers", "textes", "articles", "organes", "personnes"},
}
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
# Vues à jointure interne : une ligne racine sans parent est écartée ; l'écart est signalé.
JOINED_VIEWS = {"v_textes": "textes", "v_articles": "articles", "v_amendements": "amendements"}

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


def create_views(
    db: duckdb.DuckDBPyConnection, schema: str, source: str | None, provider: str = ""
) -> None:
    """Schéma `memory.<schema>` sur les tables de `lake.<source>`.

    `clair` doit être complet ; un autre provider incomplet est servi vide pour la table en cause,
    sauf si un adaptateur `temp_overlay_tricoteuses/<provider>/<table>.sql` sait lire le schéma brut
    Les vues à jointure interne signalent les lignes qu'elles écartent.
    """
    model = columns(db, "memory", "main")
    published = columns(db, "lake", source) if source else {}
    adapter_dir = ADAPTERS / provider
    has_adapters = adapter_dir.is_dir()

    def is_raw(table: str) -> bool:
        """Table publiée au schéma brut (clé `uid`), pas au schéma du modèle."""
        return bool({"uid", "document_uid"} & published.get(table, set()))

    db.execute(f"CREATE SCHEMA memory.{schema}")
    if has_adapters:
        for name, sql in ID_MAPS.items():
            if is_raw(name):
                db.execute(f"CREATE VIEW memory.{schema}._id_{name} AS {sql.format(source=source)}")
    for table in TABLES:
        missing = model[table] - published.get(table, set())
        adapter = adapter_dir / f"{table}.sql" if has_adapters else None
        if (
            missing
            and adapter
            and adapter.exists()
            and all(is_raw(t) for t in {table} | ADAPTER_DEPS.get(table, set()))
        ):
            sql = adapter.read_text().format(schema=schema, source=source)
            db.execute(f"CREATE VIEW memory.{schema}.{table} AS {sql}")
            uncovered = model[table] - columns(db, "memory", schema)[table]
            if uncovered:
                raise RuntimeError(f"adaptateur {adapter} incomplet : {sorted(uncovered)}")
            continue
        origin = f"lake.{source}.{table}"
        if missing:
            if schema == FALLBACK_PROVIDER:
                raise RuntimeError(
                    f"{origin} absente ou sans les colonnes du modèle : republier avec "
                    "--full-refresh ; pour un lac antérieur aux colonnes code_*, supprimer le "
                    f"schéma lake.{source} puis recharger (pipeline/README.md)"
                )
            # Rien de publié : provider jamais chargé, ce n'est pas une anomalie.
            if published:
                logger.warning("%s absente ou différente du modèle : servie vide", origin)
            origin = f"memory.main.{table}"
        db.execute(f"CREATE VIEW memory.{schema}.{table} AS SELECT * FROM {origin}")
    db.execute(f"USE memory.{schema}")
    for view in VIEWS:
        db.execute(view)
    for view, table in JOINED_VIEWS.items():
        row = fetch_one(
            db, f"SELECT (SELECT count(*) FROM {table}) - (SELECT count(*) FROM {view}) AS dropped"
        )
        if row and (dropped := row["dropped"]):
            logger.warning(
                "memory.%s.%s : %d lignes de %s ignorées, parent introuvable",
                schema,
                view,
                dropped,
                table,
            )
    db.execute("USE memory.main")


def has_rows(db: duckdb.DuckDBPyConnection, schema: str, name: str) -> bool:
    """`memory.<schema>.<name>` contient au moins une ligne."""
    return db.execute(f"SELECT 1 FROM memory.{schema}.{name} LIMIT 1").fetchone() is not None


def create_fallback_views(
    db: duckdb.DuckDBPyConnection, provider: str, primary: str, fallback: str
) -> None:
    """Schéma `memory.<provider>` : chaque table et vue de `primary`, ou de `fallback` si vide.

    Le choix est fait une fois, au démarrage, et par vue entière : les jointures restent
    dans une seule source, les id internes n'étant pas communs aux providers.
    """
    views = db.execute(
        "SELECT view_name FROM duckdb_views() "
        "WHERE database_name = 'memory' AND schema_name = $schema",
        {"schema": primary},
    ).fetchall()
    db.execute(f"CREATE SCHEMA memory.{provider}")
    # Les tables sont déjà des vues : elles figurent dans `views` comme les v_*.
    for name in dict.fromkeys((*TABLES, *(row[0] for row in views))):
        source = primary if has_rows(db, primary, name) else fallback
        db.execute(f"CREATE VIEW memory.{provider}.{name} AS SELECT * FROM memory.{source}.{name}")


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
            sources = {
                provider: "main" if provider == FALLBACK_PROVIDER else None
                for provider in PROVIDERS
            }
        else:
            attach_lake(connection, config)
            sources = PROVIDERS
        connection.execute(MODEL_SCHEMA.read_text())
        for provider, source in sources.items():
            # Un provider avec repli est construit dans un schéma interne « _src ».
            schema = provider if provider == FALLBACK_PROVIDER else f"{provider}_src"
            create_views(connection, schema, source, provider)
        for provider in PROVIDERS:
            if provider != FALLBACK_PROVIDER:
                create_fallback_views(connection, provider, f"{provider}_src", FALLBACK_PROVIDER)
        # Plus aucun réglage modifiable par une requête après l'ouverture.
        connection.execute("SET lock_configuration = true")
    except BaseException:
        connection.close()
        raise
    return connection
