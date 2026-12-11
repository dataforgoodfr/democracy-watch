"""Les deux providers sur un DuckLake local, et les formes de réponse des listes."""

from pathlib import Path

import duckdb
import pytest

from backend.api.app.core.config import Settings
from backend.api.app.core.database import quote
from backend.api.app.providers import TABLES, open_database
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
def lake_database(application, lake, monkeypatch):
    monkeypatch.setattr(application.state, "database", lake)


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
async def test_lake_reads_clair_by_default(client, lake_database, path, code):
    default = await get(client, path)
    assert default["items"]
    assert await get(client, path, source_provider="clair") == default
    assert await get(client, path, shape="count") == {"count": len(default["items"])}


async def test_lake_joins_and_labels(client, lake_database):
    dossier = await get(client, "/dossiers/DLR5L17N1")
    assert dossier["procedure_label"] == "Loi de finances de l'année"
    assert dossier["commission_fond"]["code_organe"] == "PO4"
    assert (await get(client, "/organes/PO5"))["type_label"] == "Commission permanente"
    types = await get(client, "/organes/types")
    assert {item["code"] for item in types} >= {"GP", "COMPER"}
    article = await get(client, "/articles/PRJLANR5L17B0001-10")
    assert article["alineas"] == ["Premier alinéa.", "Second alinéa."]
    assert (await get(client, "/personnes/jean-martin"))["groupe"]["code_organe"] == "PO3"
    assert (await get(client, "/personnes?code_organe=PO1&current=false"))["items"]


async def test_lake_provider_with_only_the_stub(client, lake_database):
    page = await get(client, "/dossiers", source_provider="tricoteuses")
    assert [item["code_dossier"] for item in page["items"]] == ["DLR5L17N9"]
    for path in list(LISTS)[1:]:
        assert (await get(client, path, source_provider="tricoteuses"))["items"] == []
        assert await get(client, path, source_provider="tricoteuses", shape="count") == {"count": 0}
    missing = await client.get(API + "/textes/PRJLANR5L17B0001?source_provider=tricoteuses")
    assert missing.status_code == 404


async def test_file_mode_has_no_tricoteuses(client, database):
    for path in LISTS:
        assert (await get(client, path, source_provider="tricoteuses"))["items"] == []


@pytest.mark.parametrize("canutes", ["absent", "stale"])
async def test_missing_or_stale_tricoteuses(tmp_path, compiled_model, canutes, caplog):
    sources = {"clair": "SELECT 1"}
    stale = ""
    if canutes == "stale":
        sources["canutes"], stale = STUB, "canutes"
    catalog = publish(tmp_path, compiled_model, sources, stale)
    connection = open_database(lake_settings(tmp_path, catalog))
    try:
        cursor = connection.cursor()
        cursor.execute("USE memory.tricoteuses")
        assert cursor.execute("SELECT count(*) FROM v_dossiers").fetchone() == (0,)
    finally:
        connection.close()
    assert ("dossiers" in caplog.text) == (canutes == "stale")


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
