"""Dépendances injectées dans les routes (remplaçables dans les tests)."""

from functools import cache

from .settings import SearchSettings


@cache
def get_settings() -> SearchSettings:
    """Fournit la configuration, lue une seule fois au premier appel."""
    return SearchSettings()
