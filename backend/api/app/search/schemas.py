"""Modèles de la recherche plein texte."""

from typing import Any

from pydantic import BaseModel, Field, NonNegativeInt, PositiveInt


class SearchParams(BaseModel):
    """Paramètres d'une recherche plein texte."""

    q: str = Field(min_length=1, description="Texte recherché")
    limit: PositiveInt = Field(default=20, ge=1, le=100, description="nombre de resultats max")
    offset: NonNegativeInt = Field(
        default=0, ge=0, description="retourner les resultats apres les X premiers"
    )
    page: PositiveInt | None = Field(
        default=None,
        description="""
                Request a specific results page (1-indexed).
                Use together with hitsPerPage.
                When this parameter is set, the response includes totalHits and totalPages
                instead of estimatedTotalHits.
                page and hitsPerPage take precedence over offset and limit.
                Required range: x >= 0""",
    )
    hits_per_page: PositiveInt | None = Field(
        default=None,
        description="""
            Maximum number of documents per page for pagination.
            This value determines totalPages; use it together with page.
            When set, the response includes totalHits and totalPages.
            Set to 0 to obtain the exhaustive totalHits count without returning any documents.
        """,
        serialization_alias="hitsPerPage",
    )


class SearchResponse(BaseModel):
    """Résultats paginés d'une recherche."""

    query: str
    results: list[dict[str, Any]]
    total: NonNegativeInt
    limit: PositiveInt
    offset: NonNegativeInt
