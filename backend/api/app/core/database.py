"""Curseurs de lecture, un par requête, placés dans le schéma du provider demandé."""

from collections.abc import Generator
from typing import Annotated, Any, Literal

import duckdb
from fastapi import Depends, HTTPException, Request

SourceProvider = Literal["clair", "tricoteuses"]


def quote(value: str) -> str:
    """Littéral SQL : ATTACH n'accepte pas de paramètres préparés."""
    return "'" + value.replace("'", "''") + "'"


def get_db(
    request: Request, source_provider: SourceProvider = "clair"
) -> Generator[duckdb.DuckDBPyConnection]:
    """Un curseur par requête : DuckDB n'autorise pas un curseur partagé entre threads."""
    database = request.app.state.database
    if database is None:
        raise HTTPException(503, "Base de données non configurée")
    cursor = database.cursor()
    try:
        # Valeur limitée aux littéraux de SourceProvider : un schéma ne se paramètre pas.
        cursor.execute(f"USE memory.{source_provider}")
        yield cursor
    except duckdb.Error as error:
        # E/S, S3, transaction, connexion ; DuckLake lève aussi d'autres classes quand son
        # catalogue est injoignable ou corrompu. Le reste est une erreur du code : 500.
        if not (isinstance(error, duckdb.OperationalError) or "DuckLake" in str(error)):
            raise
        raise HTTPException(503, "Base de données temporairement indisponible") from None
    finally:
        cursor.close()


Db = Annotated[duckdb.DuckDBPyConnection, Depends(get_db)]


def fetch_all(db: duckdb.DuckDBPyConnection, sql: str, params: Any = None) -> list[dict]:
    """Lignes sous forme de dictionnaires ; les STRUCT deviennent des dictionnaires imbriqués."""
    result = db.execute(sql, params)
    names = [column[0] for column in result.description]
    return [dict(zip(names, row, strict=True)) for row in result.fetchall()]


def fetch_one(db: duckdb.DuckDBPyConnection, sql: str, params: Any = None) -> dict | None:
    rows = fetch_all(db, sql, params)
    return rows[0] if rows else None
