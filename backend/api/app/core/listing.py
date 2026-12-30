"""Lecture d'une vue : page complète, codes seuls ou décompte, et objet par son code."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from duckdb import DuckDBPyConnection
from pydantic import BaseModel

from ..schemas import Count, Page, Pagination
from .cache import RESPONSES
from .database import CURSOR_PROVIDERS, FallbackOpener, fetch_all, fetch_one


def scope(db: DuckDBPyConnection) -> str:
    """Provider du curseur, qui fait partie de la clé de cache.

    Connu à l'ouverture du curseur ; une requête n'est faite que pour un curseur ouvert ailleurs.
    """
    provider = CURSOR_PROVIDERS.get(db)
    if provider is not None:
        return provider
    row = db.execute("SELECT current_schema()").fetchone()
    return row[0] if row else ""


Shape = Literal["full", "ids", "count"]


@dataclass(frozen=True)
class Listing[T: BaseModel]:
    """Vue d'un objet. `view`, `code`, `order` et les conditions sont des constantes du code."""

    view: str
    code: str  # colonne du code public
    order: str
    model: type[T]
    long: bool = False  # référentiel peu changeant : cache plus long

    def _select(
        self,
        columns: str,
        equals: dict[str, Any],
        where: Sequence[str],
        params: dict[str, Any],
    ) -> tuple[str, dict[str, Any]]:
        """`equals` : colonne de la vue -> valeur, ignorée si None."""
        equals = {name: value for name, value in equals.items() if value is not None}
        conditions = [*where, *(f"{name} = ${name}" for name in equals)]
        clause = " WHERE " + " AND ".join(conditions) if conditions else ""
        return f"SELECT {columns} FROM {self.view}{clause}", params | equals

    def _page(
        self,
        db: DuckDBPyConnection,
        columns: str,
        limit: int,
        offset: int,
        where: Sequence[str],
        params: dict[str, Any],
        equals: dict[str, Any],
    ) -> list[dict]:
        sql, values = self._select(columns, equals, where, params)
        return fetch_all(
            db,
            f"{sql} ORDER BY {self.order} LIMIT $limit OFFSET $offset",
            values | {"limit": limit, "offset": offset},
        )

    def fetch(
        self,
        db: DuckDBPyConnection,
        *,
        limit: int,
        offset: int,
        where: Sequence[str] = (),
        params: dict[str, Any] | None = None,
        **equals: Any,
    ) -> list[T]:
        rows = self._page(db, "*", limit, offset, where, params or {}, equals)
        return [self.model.model_validate(row) for row in rows]

    def get(
        self, db: DuckDBPyConnection, code: str, fallback: FallbackOpener | None = None
    ) -> T | None:
        """Objet par son code public ; repli sur `fallback` (ouvert à ce moment) si absent."""
        if not RESPONSES.enabled:
            return self._get(db, code, fallback)
        key = ("get", scope(db), self.view, code, fallback is not None)
        return RESPONSES.fetch(key, lambda: self._get(db, code, fallback), long=self.long)

    def _get(self, db: DuckDBPyConnection, code: str, fallback: FallbackOpener | None) -> T | None:
        sql = f"SELECT * FROM {self.view} WHERE {self.code} = $code"
        row = fetch_one(db, sql, {"code": code})
        if row is None and fallback is not None:
            with fallback() as cursor:
                row = fetch_one(cursor, sql, {"code": code})
        return None if row is None else self.model.model_validate(row)

    def respond(
        self,
        db: DuckDBPyConnection,
        shape: Shape,
        pagination: Pagination,
        *,
        fallback: FallbackOpener | None = None,
        where: Sequence[str] = (),
        params: dict[str, Any] | None = None,
        **equals: Any,
    ) -> Page[T] | Page[str] | Count:
        """Réponse de `db` ; si la collection est vide, celle de `fallback`.

        Le repli rejoue la même requête, sur les codes publics : les id internes ne sont pas
        communs aux providers, rien n'est jamais joint d'un provider à l'autre.
        """
        params = params or {}
        if not RESPONSES.enabled:
            return self._answer(db, shape, pagination, fallback, where, params, equals)
        key = (
            "respond",
            scope(db),
            self.view,
            shape,
            pagination.limit,
            pagination.offset,
            tuple(where),
            tuple(sorted(params.items())),
            tuple(sorted(equals.items())),
            fallback is not None,
        )
        return RESPONSES.fetch(
            key,
            lambda: self._answer(db, shape, pagination, fallback, where, params, equals),
            long=self.long,
            keep=lambda result: (
                result.count > 0 if isinstance(result, Count) else bool(result.items)
            ),
        )

    def _answer(
        self,
        db: DuckDBPyConnection,
        shape: Shape,
        pagination: Pagination,
        fallback: FallbackOpener | None,
        where: Sequence[str],
        params: dict[str, Any],
        equals: dict[str, Any],
    ) -> Page[T] | Page[str] | Count:
        result = self._respond(db, shape, pagination, where, params, equals)
        empty = result.count == 0 if isinstance(result, Count) else not result.items
        if empty and fallback is not None:
            # Une page vide au-delà de la fin d'une collection non vide n'est pas un manque.
            total = self._respond(db, "count", pagination, where, params, equals)
            if cast("Count", total).count == 0:
                with fallback() as cursor:
                    return self._respond(cursor, shape, pagination, where, params, equals)
        return result

    def _respond(
        self,
        db: DuckDBPyConnection,
        shape: Shape,
        pagination: Pagination,
        where: Sequence[str],
        params: dict[str, Any],
        equals: dict[str, Any],
    ) -> Page[T] | Page[str] | Count:
        """`count` porte sur toute la collection filtrée et ignore la pagination."""
        if shape == "count":
            sql, values = self._select("count(*) AS count", equals, where, params)
            return Count.model_validate(fetch_one(db, sql, values))
        limit, offset = pagination.limit + 1, pagination.offset
        if shape == "ids":
            rows = self._page(db, self.code, limit, offset, where, params, equals)
            return Page[str].from_items([row[self.code] for row in rows], pagination)
        items = self.fetch(db, limit=limit, offset=offset, where=where, params=params, **equals)
        # Page paramétrée par le modèle de la vue, connu seulement à l'exécution.
        page = cast("type[Page[T]]", Page.__class_getitem__(self.model))
        return page.from_items(items, pagination)
