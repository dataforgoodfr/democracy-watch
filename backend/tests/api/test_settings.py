"""Tests de la configuration de l'API."""

import pytest
from pydantic import ValidationError

from backend.api.app.search_client import MeilisearchSearchClient
from backend.api.app.settings import SearchSettings


def test_settings_valeurs_par_defaut(monkeypatch):
    for name in ("MEILISEARCH_URL", "MEILISEARCH_API_KEY", "MEILISEARCH_INDEX"):
        monkeypatch.delenv(name, raising=False)

    settings = SearchSettings()

    assert str(settings.meilisearch_url) == "http://localhost:7700/"
    assert settings.meilisearch_api_key is None
    assert settings.meilisearch_index == "amendements"


def test_settings_lus_dans_l_environnement(monkeypatch):
    monkeypatch.setenv("MEILISEARCH_URL", "http://meili:7700")
    monkeypatch.setenv("MEILISEARCH_API_KEY", "cle")
    monkeypatch.setenv("MEILISEARCH_INDEX", "textes")

    settings = SearchSettings()

    assert str(settings.meilisearch_url) == "http://meili:7700/"
    assert settings.meilisearch_api_key is not None
    assert settings.meilisearch_api_key.get_secret_value() == "cle"
    assert settings.meilisearch_index == "textes"


def test_client_construit_depuis_les_settings(monkeypatch):
    recu = {}

    class FakeMeili:
        def __init__(self, url, api_key):
            recu.update(url=url, api_key=api_key)

        def index(self, name):
            recu["index"] = name

    monkeypatch.setattr("backend.api.app.search_client.Client", FakeMeili)
    settings = SearchSettings(
        meilisearch_url="http://meili:7700", meilisearch_api_key="cle", meilisearch_index="textes"
    )

    MeilisearchSearchClient.from_settings(settings)

    assert recu == {"url": "http://meili:7700", "api_key": "cle", "index": "textes"}


@pytest.mark.parametrize("url", ["localhost:7700", "ftp://meili:7700", "pas une url"])
def test_settings_refuse_une_url_invalide(monkeypatch, url):
    monkeypatch.setenv("MEILISEARCH_URL", url)

    with pytest.raises(ValidationError):
        SearchSettings()
