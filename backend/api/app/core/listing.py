"""Lecture d'une vue : page complète, codes seuls ou décompte, et objet par son code."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from duckdb import DuckDBPyConnection
from pydantic import BaseModel

from ..schemas import Count, Page, Pagination
from .database import fetch_all, fetch_one

Shape = Literal["full", "ids", "count"]


@dataclass(frozen=True)
class Listing[T: BaseModel]:
    """Vue d'un objet. `view`, `code`, `order` et les conditions sont des constantes du code."""

    view: str
    code: str  # colonne du code public
    order: str
    model: type[T]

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

    def get(self, db: DuckDBPyConnection, code: str) -> T | None:
        row = fetch_one(db, f"SELECT * FROM {self.view} WHERE {self.code} = $code", {"code": code})
        return self.model.model_validate(row) if row is not None else None

    def respond(
        self,
        db: DuckDBPyConnection,
        shape: Shape,
        pagination: Pagination,
        *,
        where: Sequence[str] = (),
        params: dict[str, Any] | None = None,
        **equals: Any,
    ) -> Page[T] | Page[str] | Count:
        """`count` porte sur toute la collection filtrée et ignore la pagination."""
        params = params or {}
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
