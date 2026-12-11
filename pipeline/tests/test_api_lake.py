"""L'API lit un DuckLake publié par la pipeline (`run.publish_tables`)."""

import importlib
from pathlib import Path

import pytest

from pipeline.compile import compiled_sql

# L'API arrive par une autre branche : `importorskip` évite aussi un import statique irrésolu.
providers = pytest.importorskip("backend.api.app.providers")
conftest = pytest.importorskip("backend.api.tests.conftest")
cases = pytest.importorskip("backend.api.tests.test_providers")

open_database = providers.open_database
application, client, no_data_source = conftest.application, conftest.client, conftest.no_data_source
SEED = conftest.SEED
API, LISTS, STUB = cases.API, cases.LISTS, cases.STUB
get, lake_settings = cases.get, cases.lake_settings

PIPELINE = Path(__file__).resolve().parents[1]


def pipeline_run():
    """Module pipeline/run.py, qui importe ses voisins par leur nom court."""
    with pytest.MonkeyPatch.context() as patch:
        patch.syspath_prepend(str(PIPELINE))
        return importlib.import_module("run")


def publish(tmp_path, model: Path, sources: dict[str, str], stale: str = "") -> str:
    """Publie des sources synthétiques dans un DuckLake local, comme la pipeline."""
    run = pipeline_run()
    catalog = f"ducklake:{tmp_path / 'catalog'}"
    with run.connect() as connection:
        connection.execute(
            f"ATTACH {run.quote(catalog)} AS lake (DATA_PATH {run.quote(str(tmp_path / 'data'))})"
        )
        for source, script in sources.items():
            staging = tmp_path / f"{source}.duckdb"
            connection.execute(f"ATTACH {run.quote(str(staging))} AS staging")
            connection.execute(f"CREATE SCHEMA staging.{source}; USE staging.{source}")
            connection.execute(model.read_text())
            tables = run.model_tables(connection, source)
            connection.execute(script)
            connection.execute("CREATE TABLE checks (check_name VARCHAR, anomaly_count BIGINT)")
            run.set_variable(connection, "dw_run_id", "test")
            run.publish_tables(connection, source, tables, list(tables), True)
            connection.execute("USE memory; DETACH staging")
        if stale:
            connection.execute(f"ALTER TABLE lake.dw_{stale}.dossiers RENAME titre TO ancien_titre")
    return catalog


@pytest.fixture(scope="module")
def full_model(tmp_path_factory):
    """Modèle compilé, contraintes comprises."""
    return compiled_sql(PIPELINE / "sql/20_model/legal", tmp_path_factory.mktemp("model"))


@pytest.fixture(scope="module")
def lake(tmp_path_factory, full_model):
    path = tmp_path_factory.mktemp("lake")
    catalog = publish(path, full_model, {"clair": SEED.read_text(), "canutes": STUB})
    connection = open_database(lake_settings(path, catalog))
    yield connection
    connection.close()


@pytest.fixture
def lake_database(application, lake, monkeypatch):
    monkeypatch.setattr(application.state, "database", lake)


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


@pytest.mark.parametrize("canutes", ["absent", "stale"])
async def test_missing_or_stale_tricoteuses(tmp_path, full_model, canutes, caplog):
    sources = {"clair": "SELECT 1"}
    stale = ""
    if canutes == "stale":
        sources["canutes"], stale = STUB, "canutes"
    catalog = publish(tmp_path, full_model, sources, stale)
    connection = open_database(lake_settings(tmp_path, catalog))
    try:
        cursor = connection.cursor()
        cursor.execute("USE memory.tricoteuses")
        assert cursor.execute("SELECT count(*) FROM v_dossiers").fetchone() == (0,)
    finally:
        connection.close()
    assert ("dossiers" in caplog.text) == (canutes == "stale")


def test_partial_tricoteuses_is_logged(tmp_path, full_model, caplog):
    catalog = publish(tmp_path, full_model, {"clair": SEED.read_text(), "canutes": STUB})
    with pipeline_run().connect() as connection:
        connection.execute(
            f"ATTACH '{catalog}' AS lake (DATA_PATH '{tmp_path / 'data'}');"
            "DROP TABLE lake.dw_canutes.periodes_legislatives"
        )
    open_database(lake_settings(tmp_path, catalog)).close()
    assert "lake.dw_canutes.periodes_legislatives" in caplog.text


def test_stale_clair_is_refused(tmp_path, full_model):
    catalog = publish(tmp_path, full_model, {"clair": SEED.read_text()}, "clair")
    with pytest.raises(
        RuntimeError, match=r"dossiers.*--full-refresh.*supprimer le schéma lake\.dw_clair"
    ):
        open_database(lake_settings(tmp_path, catalog))
