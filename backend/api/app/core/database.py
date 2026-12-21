"""Curseurs de lecture, un par requête, placés dans le schéma du provider demandé."""

import logging
from collections.abc import Callable, Generator
from contextlib import AbstractContextManager, contextmanager
from typing import Annotated, Any, Literal
from weakref import WeakKeyDictionary

import duckdb
from fastapi import Depends, HTTPException, Request

logger = logging.getLogger(__name__)

# Provider de chaque curseur ouvert : la clé de cache en dépend, sans requête pour le savoir.
CURSOR_PROVIDERS: WeakKeyDictionary[duckdb.DuckDBPyConnection, str] = WeakKeyDictionary()

SourceProvider = Literal["clair", "tricoteuses"]
# Provider de l'API -> schéma du lac (« canutes » reste le nom côté pipeline et lac).
PROVIDERS: dict[SourceProvider, str] = {"clair": "dw_clair", "tricoteuses": "dw_canutes"}
# Provider servi par défaut ; sans `source_provider`, un code ou une collection vide y est
# cherché aussi sur FALLBACK_PROVIDER (par requête, voir Fallback).
DEFAULT_PROVIDER: SourceProvider = "tricoteuses"
# Source complète, exigée au démarrage ; repli du provider par défaut.
FALLBACK_PROVIDER: SourceProvider = "clair"


def quote(value: str) -> str:
    """Littéral SQL : ATTACH n'accepte pas de paramètres préparés."""
    return "'" + value.replace("'", "''") + "'"


@contextmanager
def open_cursor(request: Request, provider: SourceProvider) -> Generator[duckdb.DuckDBPyConnection]:
    """Un curseur par requête : DuckDB n'autorise pas un curseur partagé entre threads."""
    database = request.app.state.database
    if database is None:
        raise HTTPException(503, "Base de données non configurée")
    cursor = database.cursor()
    try:
        # Valeur limitée aux littéraux de SourceProvider : un schéma ne se paramètre pas.
        cursor.execute(f"USE memory.{provider}")
        CURSOR_PROVIDERS[cursor] = provider
        yield cursor
    except duckdb.Error as error:
        # E/S, S3, transaction, connexion ; DuckLake lève aussi d'autres classes quand son
        # catalogue est injoignable ou corrompu. Le reste est une erreur du code : 500.
        if not (isinstance(error, duckdb.OperationalError) or "DuckLake" in str(error)):
            raise
        logger.warning("Base indisponible (%s) : %s", type(error).__name__, error)
        raise HTTPException(503, "Base de données temporairement indisponible") from None
    finally:
        cursor.close()


def get_db(
    request: Request, source_provider: SourceProvider = DEFAULT_PROVIDER
) -> Generator[duckdb.DuckDBPyConnection]:
    with open_cursor(request, source_provider) as cursor:
        yield cursor


type FallbackOpener = Callable[[], AbstractContextManager[duckdb.DuckDBPyConnection]]


def get_fallback(request: Request) -> FallbackOpener | None:
    """Ouvreur paresseux du curseur de repli, sauf si le client a choisi `source_provider`.

    Rien n'est ouvert ici : l'appelant fait `with fallback() as cursor:` seulement quand le
    provider par défaut n'a rien, et le curseur est fermé en sortie du `with`.
    """
    if "source_provider" in request.query_params or DEFAULT_PROVIDER == FALLBACK_PROVIDER:
        return None
    return lambda: open_cursor(request, FALLBACK_PROVIDER)


Db = Annotated[duckdb.DuckDBPyConnection, Depends(get_db)]
# Repli sur CLAIR quand le provider par défaut ne trouve rien (None si désactivé).
Fallback = Annotated[FallbackOpener | None, Depends(get_fallback)]


def fetch_all(db: duckdb.DuckDBPyConnection, sql: str, params: Any = None) -> list[dict]:
    """Lignes sous forme de dictionnaires ; les STRUCT deviennent des dictionnaires imbriqués."""
    result = db.execute(sql, params)
    names = [column[0] for column in result.description]
    return [dict(zip(names, row, strict=True)) for row in result.fetchall()]


def fetch_one(db: duckdb.DuckDBPyConnection, sql: str, params: Any = None) -> dict | None:
    rows = fetch_all(db, sql, params)
    return rows[0] if rows else None
