"""Adaptateur Meilisearch : seul module qui connaît la librairie et le format de Meilisearch."""

from meilisearch import Client
from meilisearch.errors import MeilisearchError

from .model.search import SearchParams, SearchResponse
from .exceptions import SearchUnavailable
from .interfaces.search import SearchProtocol
from .settings import SearchSettings


class MeilisearchSearchClient(SearchProtocol):
    """Recherche en lecture seule dans un index Meilisearch."""

    def __init__(self, client: Client, index_name: str):
        self._index = client.index(index_name)

    @classmethod
    def from_settings(cls, settings: SearchSettings) -> MeilisearchSearchClient:
        """Construit le client à partir de la configuration de l'API."""
        api_key = settings.meilisearch_api_key
        # HttpUrl ajoute un « / » final, que le client Meilisearch doublerait dans ses chemins
        url = str(settings.meilisearch_url).rstrip("/")
        client = Client(url, api_key.get_secret_value() if api_key else None)
        return cls(client, settings.meilisearch_index)

    def search(self, params: SearchParams) -> SearchResponse:
        """Lance la recherche et traduit la réponse Meilisearch vers le schéma de l'API."""
        try:
            raw = self._index.search(params.q, {"limit": params.limit, "offset": params.offset})
        except MeilisearchError as error:
            raise SearchUnavailable(str(error)) from error
        return SearchResponse(
            query=params.q,
            results=raw["hits"],
            total=raw["estimatedTotalHits"],
            limit=params.limit,
            offset=params.offset,
        )
