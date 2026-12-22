"""Exceptions levées par l'API, indépendantes des services externes (Meilisearch…)."""


class SearchUnavailable(Exception):
    """Le moteur de recherche n'a pas pu répondre."""
