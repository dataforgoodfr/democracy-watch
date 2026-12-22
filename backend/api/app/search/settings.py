"""Configuration de l'API, lue dans les variables d'environnement."""

from functools import cache

from pydantic import HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class SearchSettings(BaseSettings):
    """Réglages de la recherche ; chaque champ se surcharge par la variable d'environnement
    du même nom préfixée par `MEILISEARCH_` (ex. `url` ← `MEILISEARCH_URL`)."""

    model_config = SettingsConfigDict(env_prefix="MEILISEARCH_")

    url: HttpUrl = HttpUrl("http://localhost:7700")
    search_key: SecretStr | None = None
    index: str = "amendements"


@cache
def get_settings() -> SearchSettings:
    """Fournit la configuration, lue une seule fois au premier appel."""
    return SearchSettings()
