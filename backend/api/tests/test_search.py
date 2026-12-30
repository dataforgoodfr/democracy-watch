"""Tests de la recherche : route et adaptateur Meilisearch, sans vrai Meilisearch."""

from typing import cast

import pytest
from meilisearch import Client
from meilisearch.errors import MeilisearchCommunicationError

from backend.api.app.search.client import MeilisearchSearchClient
from backend.api.app.search.exceptions import SearchUnavailable
from backend.api.app.search.interface import SearchProtocol
from backend.api.app.search.schemas import SearchParams, SearchResponse


class FakeSearchClient:
    """Client de recherche factice qui renvoie une réponse fixe ou lève une erreur."""

    def __init__(self, error: Exception | None = None):
        self.error = error
        self.received: SearchParams | None = None

    def search(self, params: SearchParams) -> SearchResponse:
        self.received = params
        if self.error:
            raise self.error
        return SearchResponse(
            query=params.q,
            results=[{"id": 1}],
            total=1,
            limit=params.limit,
            offset=params.offset,
        )


SEARCH = "/api/v0/search"


@pytest.fixture
def use_client(monkeypatch, client):
    """Fait construire à la route le client de recherche fourni au lieu du client Meilisearch."""

    def _use(fake: SearchProtocol):
        monkeypatch.setattr(MeilisearchSearchClient, "from_settings", lambda settings: fake)
        return client

    return _use


async def test_search_transmet_la_pagination(use_client):
    fake = FakeSearchClient()

    reponse = await use_client(fake).get(SEARCH, params={"q": "climat", "limit": 5, "offset": 10})

    assert reponse.status_code == 200
    assert reponse.json() == {
        "query": "climat",
        "results": [{"id": 1}],
        "total": 1,
        "limit": 5,
        "offset": 10,
    }
    assert fake.received == SearchParams(q="climat", limit=5, offset=10)


async def test_search_renvoie_503_si_moteur_indisponible(use_client):
    reponse = await use_client(FakeSearchClient(SearchUnavailable("down"))).get(
        SEARCH, params={"q": "climat"}
    )

    assert reponse.status_code == 503


@pytest.mark.parametrize(
    "params", [{}, {"q": ""}, {"q": "x", "limit": 0}, {"q": "x", "offset": -1}]
)
async def test_search_refuse_les_parametres_invalides(use_client, params):
    assert (await use_client(FakeSearchClient()).get(SEARCH, params=params)).status_code == 422


def test_search_params_exporte_hits_per_page_en_camel_case():
    dump = SearchParams(q="climat", hits_per_page=5).model_dump(by_alias=True)

    assert dump["hitsPerPage"] == 5
    assert "hits_per_page" not in dump


async def test_search_sans_page_ne_transmet_pas_la_pagination_par_page(use_client):
    fake = FakeSearchClient()

    reponse = await use_client(fake).get(SEARCH, params={"q": "climat"})

    assert reponse.status_code == 200
    assert fake.received is not None
    assert fake.received.page is None
    # sans page, la pagination reste en limit/offset côté Meilisearch
    assert "page" not in fake.received.model_dump(by_alias=True, exclude_none=True)


def test_search_params_accepte_une_pagination_par_page_explicitement_vide():
    params = SearchParams(q="climat", page=None, hits_per_page=None)

    assert params.page is None
    assert params.hits_per_page is None


class FakeIndex:
    """Index Meilisearch factice."""

    def __init__(self, raw=None, error=None):
        self.raw, self.error = raw, error
        self.calls = []

    def search(self, query, options):
        self.calls.append((query, options))
        if self.error:
            raise self.error
        return self.raw


class FakeMeili:
    def __init__(self, index):
        self._index = index

    def index(self, name):
        return self._index


def test_adaptateur_traduit_la_reponse_meilisearch():
    index = FakeIndex(raw={"hits": [{"id": 3}], "estimatedTotalHits": 42, "processingTimeMs": 1})
    client = MeilisearchSearchClient(cast(Client, FakeMeili(index)), "amendements")

    reponse = client.search(SearchParams(q="climat", limit=5, offset=10))

    assert index.calls == [("climat", {"limit": 5, "offset": 10})]
    assert reponse == SearchResponse(
        query="climat", results=[{"id": 3}], total=42, limit=5, offset=10
    )


def test_adaptateur_envoie_la_pagination_par_page_en_camel_case():
    index = FakeIndex(raw={"hits": [], "totalHits": 7, "totalPages": 2})
    client = MeilisearchSearchClient(cast(Client, FakeMeili(index)), "amendements")

    reponse = client.search(SearchParams(q="climat", page=2, hits_per_page=5))

    assert index.calls == [("climat", {"limit": 20, "offset": 0, "page": 2, "hitsPerPage": 5})]
    assert reponse.total == 7


def test_adaptateur_accepte_une_recherche_sans_resultat():
    index = FakeIndex(raw={"hits": [], "estimatedTotalHits": 0})
    client = MeilisearchSearchClient(cast(Client, FakeMeili(index)), "amendements")

    reponse = client.search(SearchParams(q="introuvable"))

    assert reponse == SearchResponse(query="introuvable", results=[], total=0, limit=20, offset=0)


def test_adaptateur_traduit_les_erreurs_meilisearch():
    index = FakeIndex(error=MeilisearchCommunicationError("connexion refusée"))
    client = MeilisearchSearchClient(cast(Client, FakeMeili(index)), "amendements")

    with pytest.raises(SearchUnavailable):
        client.search(SearchParams(q="climat"))
