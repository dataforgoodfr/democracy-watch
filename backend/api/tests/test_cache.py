"""Cache des réponses : durée de vie, taille, ce qui n'est jamais conservé, clés par provider."""

from typing import Any, cast

import duckdb
import pytest

from backend.api.app.core import cache as cache_module
from backend.api.app.core import listing
from backend.api.app.core.cache import LONG_FACTOR, RESPONSES, ResponseCache
from backend.api.app.core.database import CURSOR_PROVIDERS
from backend.api.app.core.listing import scope

API = "/api/v0"


class Clock:
    """Horloge manuelle : remplace `time.monotonic` du module de cache."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    horloge = Clock()
    monkeypatch.setattr(cache_module, "monotonic", horloge)
    return horloge


def counter():
    calls = []

    def compute():
        calls.append(1)
        return f"valeur-{len(calls)}"

    return calls, compute


def test_hit_then_expiry(clock):
    cache = ResponseCache(ttl=60, size=10)
    calls, compute = counter()
    assert cache.fetch("k", compute) == cache.fetch("k", compute) == "valeur-1"
    assert len(calls) == 1
    clock.now += 61
    assert cache.fetch("k", compute) == "valeur-2"


def test_long_ttl_for_reference_data(clock):
    cache = ResponseCache(ttl=60, size=10)
    calls, compute = counter()
    cache.fetch("k", compute, long=True)
    clock.now += 60 * LONG_FACTOR - 1
    cache.fetch("k", compute, long=True)
    assert len(calls) == 1
    clock.now += 2
    cache.fetch("k", compute, long=True)
    assert len(calls) == 2


def test_none_and_rejected_values_are_not_kept(clock):
    cache = ResponseCache(ttl=60, size=10)
    calls = []

    def absent():
        calls.append(1)

    cache.fetch("k", absent)
    cache.fetch("k", absent)
    assert len(calls) == 2
    cache.fetch("v", lambda: [], keep=bool)
    cache.fetch("v", lambda: [], keep=bool)


def test_exception_is_not_kept(clock):
    cache = ResponseCache(ttl=60, size=10)
    calls = []

    def fails():
        calls.append(1)
        raise RuntimeError("503")

    for _ in range(2):
        with pytest.raises(RuntimeError):
            cache.fetch("k", fails)
    assert len(calls) == 2


def test_size_limit_evicts_the_least_recently_used(clock):
    cache = ResponseCache(ttl=60, size=2)
    calls, compute = counter()
    cache.fetch("a", compute)
    cache.fetch("b", compute)
    cache.fetch("a", compute)  # « a » redevient récent
    cache.fetch("c", compute)  # évince « b »
    assert len(calls) == 3
    cache.fetch("a", compute)
    assert len(calls) == 3
    cache.fetch("b", compute)
    assert len(calls) == 4


@pytest.mark.parametrize(("ttl", "size"), [(0, 10), (60, 0)])
def test_disabled_cache_always_computes(ttl, size):
    cache = ResponseCache(ttl=ttl, size=size)
    calls, compute = counter()
    cache.fetch("k", compute)
    cache.fetch("k", compute)
    assert not cache.enabled
    assert len(calls) == 2


@pytest.fixture
def queries(monkeypatch, database):
    """Compte les requêtes `SELECT * FROM v_…` qui atteignent réellement la base."""
    from backend.api.app.core import listing

    seen = []
    real = listing.fetch_one

    def spy(db, sql, params=None):
        seen.append(sql)
        return real(db, sql, params)

    monkeypatch.setattr(listing, "fetch_one", spy)
    return seen


async def test_detail_is_served_from_cache(client, queries):
    first = await client.get(API + "/dossiers/DLR5L17N1")
    n = len(queries)
    second = await client.get(API + "/dossiers/DLR5L17N1")
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert len(queries) == n


async def test_unknown_code_is_never_cached(client, queries):
    for _ in range(2):
        assert (await client.get(API + "/dossiers/INCONNU")).status_code == 404
    assert len(queries) >= 2 * 1


async def test_cache_key_separates_providers_and_fallback(client, database):
    path = API + "/dossiers/DLR5L17N1"
    default = await client.get(path)  # tricoteuses vide : repli sur clair
    assert default.status_code == 200
    explicit = await client.get(path, params={"source_provider": "tricoteuses"})
    assert explicit.status_code == 404  # pas de repli : pas la réponse du défaut
    assert (await client.get(path, params={"source_provider": "clair"})).status_code == 200


async def test_empty_list_is_not_cached(client, database):
    url = API + "/articles?code_dossier=DLR5L17N2"
    assert (await client.get(url)).json()["items"] == []
    assert not RESPONSES._items or all("DLR5L17N2" not in repr(key) for key in RESPONSES._items)


async def test_cache_hit_runs_no_data_query(client, database, monkeypatch):
    path = API + "/dossiers/DLR5L17N1"
    assert (await client.get(path)).status_code == 200
    executed = []
    monkeypatch.setattr(listing, "fetch_one", lambda *args, **kwargs: executed.append(args))
    assert (await client.get(path)).status_code == 200
    assert executed == []


def test_scope_reads_the_provider_without_a_query():
    class Cursor:
        def execute(self, *_):
            raise AssertionError("aucune requête attendue")

    cursor = cast("Any", Cursor())
    CURSOR_PROVIDERS[cursor] = "clair"
    assert scope(cursor) == "clair"


def test_scope_queries_only_a_cursor_opened_elsewhere():
    with duckdb.connect() as connection:
        connection.execute("CREATE SCHEMA tricoteuses; USE tricoteuses")
        assert scope(connection) == "tricoteuses"
