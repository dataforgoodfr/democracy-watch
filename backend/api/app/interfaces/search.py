"""Interface du moteur de recherche, indépendante de son implémentation (Meilisearch…)."""

from typing import Protocol

from ..model.search import SearchParams, SearchResponse


class SearchProtocol(Protocol):
    """Ce que les routes attendent d'un moteur de recherche."""

    def search(self, params: SearchParams) -> SearchResponse:
        """Lance la recherche ; lève SearchUnavailable si le moteur ne répond pas."""
        ...
