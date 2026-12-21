"""Les deux providers sur un DuckLake local, et les formes de réponse des listes."""

from contextlib import contextmanager
from pathlib import Path
from typing import cast

import duckdb
import pytest

from backend.api.app.core import database
from backend.api.app.core.config import Settings
from backend.api.app.core.database import quote
from backend.api.app.providers import TABLES, attach_lake, open_database, with_connect_timeout
from backend.api.tests.conftest import SEED

API = "/api/v0"
LISTS = {
    "/dossiers": "code_dossier",
    "/textes": "code_texte",
    "/articles?code_dossier=DLR5L17N1": "code_article",
    "/amendements?code_dossier=DLR5L17N1&code_texte=PRJLANR5L17B0001": "code_amendement",
    "/organes": "code_organe",
    "/groupes_politiques": "code_organe",
    "/personnes?code_organe=PO1": "code_personne",
}
STUB = (
    "INSERT INTO dossiers (id, code_dossier, titre, statut) "
    "VALUES (1, 'DLR5L17N9', 'Dossier canutes', 'en_cours')"
)


def publish(tmp_path, model: Path, sources: dict[str, str], stale: str = "") -> str:
    """Petit DuckLake local à la forme du lac : `lake.dw_<source>`, ENUM en VARCHAR."""
    catalog = f"ducklake:{tmp_path / 'catalog'}"
    with duckdb.connect() as connection:
        connection.execute(
            f"ATTACH {quote(catalog)} AS lake (DATA_PATH {quote(str(tmp_path / 'data'))})"
        )
        for source, script in sources.items():
            connection.execute(f"ATTACH ':memory:' AS {source}; USE {source}")
            connection.execute(model.read_text())
            connection.execute(script)
            connection.execute(f"CREATE SCHEMA lake.dw_{source}")
            for table in TABLES:
                columns = connection.execute(
                    "SELECT column_name, data_type FROM duckdb_columns() "
                    "WHERE database_name = ? AND table_name = ? ORDER BY column_index",
                    [source, table],
                ).fetchall()
                select = ", ".join(
                    f'"{name}"::VARCHAR AS "{name}"' if kind.startswith("ENUM(") else f'"{name}"'
                    for name, kind in columns
                )
                connection.execute(
                    f"CREATE TABLE lake.dw_{source}.{table} AS SELECT {select} FROM {table}"
                )
            connection.execute(f"USE memory; DETACH {source}")
        if stale:
            connection.execute(f"ALTER TABLE lake.dw_{stale}.dossiers RENAME titre TO ancien_titre")
    return catalog


def lake_settings(tmp_path, catalog: str) -> Settings:
    return Settings(
        _env_file=None, DUCKLAKE_CATALOG=catalog, DUCKLAKE_DATA_PATH=str(tmp_path / "data")
    )


@pytest.fixture(scope="module")
def lake(tmp_path_factory, compiled_model):
    path = tmp_path_factory.mktemp("lake")
    catalog = publish(path, compiled_model, {"clair": SEED.read_text(), "canutes": STUB})
    connection = open_database(lake_settings(path, catalog))
    yield connection
    connection.close()


@pytest.fixture
def lake_database(application, lake):
    application.state.database = lake
    yield
    # Débrancher avant l'arrêt de l'application : elle fermerait le lac partagé.
    application.state.database = None


async def get(client, path, **params):
    # httpx remplace la chaîne de requête du chemin par `params` : on les fusionne.
    path, _, query = path.partition("?")
    params = dict(pair.split("=") for pair in query.split("&") if pair) | params
    response = await client.get(API + path, params=params)
    assert response.status_code == 200, response.json()
    return response.json()


@pytest.mark.parametrize(("path", "code"), LISTS.items())
async def test_shapes(client, database, path, code):
    full = await get(client, path)
    expected = [item[code] for item in full["items"]]
    assert expected
    ids = await get(client, path, shape="ids")
    assert ids == {"items": expected, "limit": 20, "offset": 0, "has_more": False}
    assert await get(client, path, shape="count") == {"count": len(expected)}
    # `count` porte sur la collection entière, `ids` suit la pagination.
    assert await get(client, path, shape="count", limit=1, offset=1) == {"count": len(expected)}
    page = await get(client, path, shape="ids", limit=1)
    assert (page["items"], page["has_more"]) == (expected[:1], len(expected) > 1)


@pytest.mark.parametrize("path", LISTS)
@pytest.mark.parametrize("query", [{"shape": "tout"}, {"source_provider": "canutes"}])
async def test_unknown_shape_or_provider(client, database, path, query):
    path, _, existing = path.partition("?")
    params = dict(pair.split("=") for pair in existing.split("&") if pair) | query
    assert (await client.get(API + path, params=params)).status_code == 422


@pytest.mark.parametrize(
    "name", ["dossier_uid", "texte_uid", "article_uid", "organe_uid", "groupe_uid"]
)
@pytest.mark.parametrize("path", ["/dossiers", "/textes", "/personnes?code_organe=PO1"])
async def test_removed_parameters(client, database, path, name):
    separator = "&" if "?" in path else "?"
    response = await client.get(f"{API}{path}{separator}{name}=x")
    assert response.status_code == 422
    assert name in response.json()["detail"]


@pytest.mark.parametrize(("path", "code"), LISTS.items())
async def test_lake_reads_tricoteuses_by_default(client, lake_database, path, code):
    default = await get(client, path)
    assert default["items"]
    # Choisi explicitement, le provider est servi tel quel ; par défaut, CLAIR complète le vide.
    explicit = await get(client, path, source_provider="tricoteuses")
    assert explicit in (default, {**default, "items": []})
    assert await get(client, path, shape="count") == {"count": len(default["items"])}


async def test_lake_joins_and_labels(client, lake_database):
    dossier = await get(client, "/dossiers/DLR5L17N1", source_provider="clair")
    assert dossier["procedure_label"] == "Loi de finances de l'année"
    assert dossier["commission_fond"]["code_organe"] == "PO4"
    assert (await get(client, "/organes/PO5", source_provider="clair"))["type_label"] == (
        "Commission permanente"
    )
    types = await get(client, "/organes/types")
    assert {item["code"] for item in types} >= {"GP", "COMPER"}
    article = await get(client, "/articles/PRJLANR5L17B0001-10", source_provider="clair")
    assert article["alineas"] == ["Premier alinéa.", "Second alinéa."]
    assert (await get(client, "/personnes/jean-martin", source_provider="clair"))["groupe"][
        "code_organe"
    ] == "PO3"
    assert (await get(client, "/personnes?code_organe=PO1&current=false"))["items"]


async def test_lake_provider_with_only_the_stub(client, lake_database):
    """Collection remplie côté tricoteuses : servie telle quelle ; vide : repli sur clair."""
    page = await get(client, "/dossiers")
    assert [item["code_dossier"] for item in page["items"]] == ["DLR5L17N9"]
    for path in list(LISTS)[1:]:
        fallback = await get(client, path)
        assert fallback["items"]
        assert fallback == await get(client, path, source_provider="clair")
        # Provider choisi explicitement : aucun repli.
        assert (await get(client, path, source_provider="tricoteuses"))["items"] == []
    assert (await client.get(API + "/textes/PRJLANR5L17B0001")).status_code == 200
    explicit = await client.get(API + "/textes/PRJLANR5L17B0001?source_provider=tricoteuses")
    assert explicit.status_code == 404
    assert (await client.get(API + "/textes/INCONNU")).status_code == 404


async def test_file_mode_falls_back_to_clair(client, database):
    """Un fichier ne porte que CLAIR : tricoteuses, tout vide, s'y replie (sauf choix explicite)."""
    for path in LISTS:
        fallback = await get(client, path)
        assert fallback["items"]
        assert fallback == await get(client, path, source_provider="clair")
        assert (await get(client, path, source_provider="tricoteuses"))["items"] == []


@pytest.mark.parametrize("canutes", ["absent", "stale"])
async def test_missing_or_stale_tricoteuses(tmp_path, compiled_model, canutes, caplog):
    sources = {"clair": SEED.read_text()}
    stale = ""
    if canutes == "stale":
        sources["canutes"], stale = STUB, "canutes"
    catalog = publish(tmp_path, compiled_model, sources, stale)
    connection = open_database(lake_settings(tmp_path, catalog))
    try:
        cursor = connection.cursor()
        cursor.execute("USE memory.tricoteuses")
        # Servi tel quel, vide : le repli sur CLAIR se fait par requête, pas à l'ouverture.
        assert cursor.execute("SELECT count(*) FROM v_dossiers").fetchone() == (0,)
    finally:
        connection.close()
    assert ("dossiers" in caplog.text) == (canutes == "stale")


def test_inner_join_orphans_are_logged(tmp_path, compiled_model, caplog):
    """Un texte sans dossier joint est écarté par la vue : l'écart est signalé."""
    sources = {
        "clair": SEED.read_text(),
        "canutes": STUB + ";INSERT INTO periodes_legislatives (id, numero) VALUES (1, 17);"
        "INSERT INTO textes (id, code_texte, dossier_id, periode_legislative_id) "
        "VALUES (1, 'TX1', 1, 1), (2, 'TX2', 999, 1)",
    }
    catalog = publish(tmp_path, compiled_model, sources)
    open_database(lake_settings(tmp_path, catalog)).close()
    assert "v_textes : 1 lignes de textes" in caplog.text


def test_partial_tricoteuses_is_logged(tmp_path, compiled_model, caplog):
    catalog = publish(tmp_path, compiled_model, {"clair": SEED.read_text(), "canutes": STUB})
    with duckdb.connect() as connection:
        connection.execute(
            f"ATTACH '{catalog}' AS lake (DATA_PATH '{tmp_path / 'data'}');"
            "DROP TABLE lake.dw_canutes.periodes_legislatives"
        )
    open_database(lake_settings(tmp_path, catalog)).close()
    assert "lake.dw_canutes.periodes_legislatives" in caplog.text


def test_stale_clair_is_refused(tmp_path, compiled_model):
    catalog = publish(tmp_path, compiled_model, {"clair": SEED.read_text()}, "clair")
    with pytest.raises(
        RuntimeError, match=r"dossiers.*--full-refresh.*supprimer le schéma lake\.dw_clair"
    ):
        open_database(lake_settings(tmp_path, catalog))


# Tricoteuses partiel : un dossier, un texte et un article qui n'existent pas dans CLAIR.
PARTIAL = (
    STUB + ";INSERT INTO periodes_legislatives (id, numero) VALUES (1, 17);"
    "INSERT INTO textes (id, code_texte, dossier_id, periode_legislative_id, chambre, nature, "
    "ordre_dossier) VALUES (1, 'TX9', 1, 1, 'assemblee', 'projet', 1);"
    "INSERT INTO articles (id, texte_id, ordre, ordre_place, est_emplacement, numero, libelle) "
    "VALUES (1, 1, 1, 10, false, 'PREMIER', 'Article premier')"
)


@pytest.fixture
def partial_lake(application, tmp_path, compiled_model):
    catalog = publish(tmp_path, compiled_model, {"clair": SEED.read_text(), "canutes": PARTIAL})
    connection = open_database(lake_settings(tmp_path, catalog))
    application.state.database = connection
    yield
    application.state.database = None
    connection.close()


async def test_partial_tricoteuses_serves_its_own_records(client, partial_lake):
    assert (await client.get(API + "/dossiers/DLR5L17N9")).status_code == 200
    page = await get(client, "/articles?code_dossier=DLR5L17N9")
    assert [item["code_article"] for item in page["items"]] == ["TX9-10"]


@pytest.mark.parametrize(
    "path",
    ["/dossiers/DLR5L17N1", "/textes/PRJLANR5L17B0001", "/articles/PRJLANR5L17B0001-10"],
)
async def test_partial_tricoteuses_still_reaches_clair_records(client, partial_lake, path):
    """Enregistrement présent seulement dans CLAIR : joignable avec le provider par défaut."""
    assert (await client.get(API + path)).status_code == 200
    # Choisi explicitement, tricoteuses ne se replie pas.
    explicit = await client.get(API + path, params={"source_provider": "tricoteuses"})
    assert explicit.status_code == 404


async def test_partial_tricoteuses_filtered_list_falls_back(client, partial_lake):
    """Dossier absent de tricoteuses : ses articles viennent de CLAIR, par code public."""
    clair = await get(client, "/articles?code_dossier=DLR5L17N1", source_provider="clair")
    assert clair["items"]
    assert await get(client, "/articles?code_dossier=DLR5L17N1") == clair
    # Un dossier connu de tricoteuses garde ses propres articles.
    own = await get(client, "/articles?code_dossier=DLR5L17N9")
    assert [item["code_article"] for item in own["items"]] == ["TX9-10"]


@pytest.mark.parametrize("shape", ["full", "ids", "count"])
async def test_fallback_keeps_the_requested_shape(client, partial_lake, shape):
    path = "/articles?code_dossier=DLR5L17N1"
    assert await get(client, path, shape=shape) == await get(
        client, path, shape=shape, source_provider="clair"
    )


async def test_fallback_pagination_follows_clair(client, partial_lake):
    path = "/articles?code_dossier=DLR5L17N1&limit=2"
    for offset in (0, 2, 10):
        assert await get(client, path, offset=offset) == await get(
            client, path, offset=offset, source_provider="clair"
        )


async def test_no_fallback_past_the_end_of_a_non_empty_collection(client, partial_lake):
    """Tricoteuses a des articles pour ce dossier : une page vide plus loin n'est pas un manque."""
    page = await get(client, "/articles?code_dossier=DLR5L17N9&offset=5")
    assert page["items"] == []
    assert (await get(client, "/articles?code_dossier=DLR5L17N9&shape=count"))["count"] == 1


async def test_fallback_filtered_personnes_and_nothing_anywhere(client, partial_lake):
    path = "/personnes?code_organe=PO1"
    clair = await get(client, path, source_provider="clair")
    assert clair["items"]
    assert await get(client, path) == clair
    # Inconnu des deux providers : liste vide, ou 404 pour un objet.
    assert (await get(client, "/articles?code_dossier=INCONNU"))["items"] == []
    assert (await get(client, "/articles?code_dossier=INCONNU", shape="count"))["count"] == 0
    for path in ("/dossiers/INCONNU", "/articles/INCONNU", "/personnes/inconnu"):
        assert (await client.get(API + path)).status_code == 404


async def test_explicit_clair_has_no_second_lookup(client, partial_lake):
    explicit = {"source_provider": "clair"}
    assert (await client.get(API + "/dossiers/DLR5L17N1", params=explicit)).status_code == 200
    # Présent seulement chez tricoteuses : clair choisi explicitement ne le voit pas.
    assert (await client.get(API + "/dossiers/DLR5L17N9", params=explicit)).status_code == 404


def test_catalog_connect_timeout_reaches_postgres_secret(tmp_path):
    """Le délai de connexion au catalogue est transmis au secret postgres, sans réseau."""

    class Recorder:
        def __init__(self):
            self.calls = []

        def execute(self, sql, params=None):
            self.calls.append((sql, params))

    config = Settings(
        _env_file=None,
        DUCKLAKE_DATA_PATH=str(tmp_path / "data"),
        DUCKLAKE_PG_CONNECT_TIMEOUT=7,
    )
    db = Recorder()
    attach_lake(cast(duckdb.DuckDBPyConnection, db), config)
    sql, params = db.calls[0]
    assert "CONNECT_TIMEOUT $connect_timeout" in sql
    assert params["connect_timeout"] == 7


def test_catalog_keepalive_options_reach_postgres_secret(tmp_path):
    """Keepalive TCP et tcp_user_timeout bornent une connexion morte au catalogue."""
    calls = []

    class Recorder:
        def execute(self, sql, params=None):
            calls.append((sql, params))

    config = Settings(_env_file=None, DUCKLAKE_DATA_PATH=str(tmp_path / "data"))
    attach_lake(cast(duckdb.DuckDBPyConnection, Recorder()), config)
    sql, params = calls[0]
    assert "TCP_USER_TIMEOUT $tcp_user_timeout" in sql
    assert params["keepalives"] == 1


@pytest.mark.parametrize(
    ("catalog", "expected"),
    [
        (
            "ducklake:postgres:host=h dbname=d",
            "ducklake:postgres:host=h dbname=d connect_timeout=5",
        ),
        (
            "ducklake:postgres:host=h connect_timeout=2",
            "ducklake:postgres:host=h connect_timeout=2",
        ),
        (
            "ducklake:postgres:postgresql://u@h/d",
            "ducklake:postgres:postgresql://u@h/d?connect_timeout=5",
        ),
        (
            "ducklake:postgres:postgres://u@h/d?sslmode=require",
            "ducklake:postgres:postgres://u@h/d?sslmode=require&connect_timeout=5",
        ),
        ("ducklake:postgres:", "ducklake:postgres:"),
        ("ducklake:/tmp/meta.ducklake", "ducklake:/tmp/meta.ducklake"),
    ],
)
def test_with_connect_timeout(catalog, expected):
    assert with_connect_timeout(catalog, 5) == expected


@pytest.fixture
def opened(monkeypatch):
    """Providers dont un curseur a été ouvert, et fermé, par open_cursor."""
    events: list[tuple[str, str]] = []
    original = database.open_cursor

    @contextmanager
    def spy(request, provider):
        events.append(("open", provider))
        try:
            with original(request, provider) as cursor:
                yield cursor
        finally:
            events.append(("close", provider))

    monkeypatch.setattr(database, "open_cursor", spy)
    return events


async def test_fallback_cursor_is_not_opened_when_primary_answers(client, partial_lake, opened):
    for path in ("/dossiers/DLR5L17N9", "/articles?code_dossier=DLR5L17N9"):
        assert (await client.get(API + path)).status_code == 200
    # Seul le curseur du provider par défaut : jamais celui du repli.
    assert opened == [("open", "tricoteuses"), ("close", "tricoteuses")] * 2


async def test_fallback_cursor_is_opened_on_a_miss_then_closed(client, partial_lake, opened):
    assert (await client.get(API + "/dossiers/DLR5L17N1")).status_code == 200
    assert opened == [
        ("open", "tricoteuses"),
        ("open", "clair"),
        ("close", "clair"),
        ("close", "tricoteuses"),
    ]
    opened.clear()
    assert (await get(client, "/articles?code_dossier=DLR5L17N1"))["items"]
    assert opened.count(("open", "clair")) == opened.count(("close", "clair")) == 1


async def test_fallback_cursor_never_opened_with_explicit_provider(client, partial_lake, opened):
    for provider in ("tricoteuses", "clair"):
        await client.get(API + "/dossiers/INCONNU", params={"source_provider": provider})
        await client.get(
            API + "/articles?code_dossier=INCONNU", params={"source_provider": provider}
        )
    assert {provider for _, provider in opened} == {"tricoteuses", "clair"}
    assert len(opened) == 8  # un curseur par requête, aucun de repli
