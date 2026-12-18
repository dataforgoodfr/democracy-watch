"""Adaptateur Meilisearch : seul module qui connaît la librairie et le format de Meilisearch."""

from meilisearch import Client
from meilisearch.errors import MeilisearchError

from .exceptions import SearchUnavailable
from .interfaces.search import SearchProtocol
from .model.search import SearchParams, SearchResponse
from .settings import SearchSettings


class MeilisearchSearchClient(SearchProtocol):
    """Recherche en lecture seule dans un index Meilisearch."""

    def __init__(self, client: Client, index_name: str):
        self._index = client.index(index_name)

    @classmethod
    def from_settings(cls, settings: SearchSettings) -> MeilisearchSearchClient:
        """Construit le client à partir de la configuration de l'API."""
        search_key = settings.search_key
        # HttpUrl ajoute un « / » final, que le client Meilisearch doublerait dans ses chemins
        url = str(settings.url).rstrip("/")
        client = Client(url, search_key.get_secret_value() if search_key else None)
        return cls(client, settings.index)

    def search(self, params: SearchParams) -> SearchResponse:
        """Lance la recherche et traduit la réponse Meilisearch vers le schéma de l'API."""

        try:
            raw = self._index.search(
                params.q,
                params.model_dump(by_alias=True, exclude_none=True, exclude={"q"}),
            )
        except MeilisearchError as error:
            raise SearchUnavailable(str(error)) from error
        return SearchResponse(
            query=params.q,
            results=raw["hits"],
            # avec page ou hitsPerPage, Meilisearch renvoie totalHits au lieu d'estimatedTotalHits
            total=raw.get("totalHits", raw.get("estimatedTotalHits")),
            limit=params.limit,
            offset=params.offset,
        )
