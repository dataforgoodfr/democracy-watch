"""Modèles de la recherche plein texte."""

from typing import Any

from pydantic import BaseModel, Field


class SearchParams(BaseModel):
    """Paramètres d'une recherche plein texte."""

    q: str = Field(min_length=1, description="Texte recherché")
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class SearchResponse(BaseModel):
    """Résultats paginés d'une recherche."""

    query: str
    results: list[dict[str, Any]]
    total: int
    limit: int
    offset: int
