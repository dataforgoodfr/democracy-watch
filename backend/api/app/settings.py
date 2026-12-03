"""Configuration de l'API, lue dans les variables d'environnement."""

from pydantic import HttpUrl, SecretStr
from pydantic_settings import BaseSettings


class SearchSettings(BaseSettings):
    """Réglages de la recherche ; chaque champ se surcharge par la variable d'environnement du même nom."""

    meilisearch_url: HttpUrl = HttpUrl("http://localhost:7700")
    meilisearch_api_key: SecretStr | None = None
    meilisearch_index: str = "amendements"
