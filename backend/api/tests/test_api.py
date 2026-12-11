from unittest.mock import Mock

import duckdb
import pytest
from anyio import get_cancelled_exc_class
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient
from starlette.requests import Request

from backend.api.app import main, providers
from backend.api.app.core.config import Settings
from backend.api.app.core.database import get_db
from backend.api.app.providers import open_database
from backend.api.tests.conftest import model_file

PROTECTED_PATHS = [
    "/dossiers",
    "/dossiers/D1",
    "/textes",
    "/textes/T1",
    "/articles?code_dossier=D1",
    "/articles/A1",
    "/amendements?code_dossier=D1&code_texte=T1",
    "/amendements/A1",
    "/organes",
    "/organes/types",
    "/organes/O1",
    "/groupes_politiques",
    "/groupes_politiques/G1",
    "/personnes?code_organe=O1",
    "/personnes/P1",
    "/search?q=loi",
]


@pytest.mark.parametrize("path", PROTECTED_PATHS)
@pytest.mark.parametrize(
    "authorization", [None, "", "Bearer ", "Bearer incorrect", "Basic incorrect"]
)
async def test_business_routes_require_password(client, application, path, authorization):
    database = Mock(side_effect=AssertionError("Aucun accès DB autorisé"))
    application.state.database = database
    client.headers.pop("Authorization")
    if authorization is not None:
        client.headers["Authorization"] = authorization
    response = await client.get("/api/v0" + path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["type"] == "about:blank"
    assert "?" not in response.json()["instance"]
    assert (await client.get("/health")).status_code == 200
    database.cursor.assert_not_called()


async def test_missing_password_fails_closed():
    app = main.create_app(Settings(_env_file=None, API_PASSWORD=None, DATA_PATH=None))
    async with app.router.lifespan_context(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            for path in PROTECTED_PATHS:
                assert (await client.get("/api/v0" + path)).status_code == 503
            with pytest.raises(HTTPException) as error:
                next(get_db(Request({"type": "http", "app": app})))
            assert error.value.status_code == 503


@pytest.mark.parametrize(
    "query",
    [
        "q=",
        "q=%20",
        "q=x&types=unknown",
        "q=x",
        "q=loi&page=0",
        "q=loi&hits_per_page=101",
        "q=loi&legislature=x",
        "q=loi&semantic_ratio=2",
    ],
)
async def test_search_validation(client, query):
    response = await client.get("/api/v0/search?" + query)
    assert response.status_code == response.json()["status"] == 422
    assert response.headers["content-type"] == "application/problem+json"


async def test_openapi_contract(client):
    spec = (await client.get("/openapi.json")).json()
    for path, methods in spec["paths"].items():
        if path.startswith("/api/v0"):
            operation = methods["get"]
            assert operation["security"] == [{"HTTPBearer": []}]
            assert "application/problem+json" in operation["responses"]["422"]["content"]
            assert "application/json" not in operation["responses"]["422"]["content"]


async def test_openapi_parameter_names(client):
    spec = (await client.get("/openapi.json")).json()
    names = {
        path.removeprefix("/api/v0/"): {
            item["name"] for item in methods["get"].get("parameters", [])
        }
        for path, methods in spec["paths"].items()
    }
    provider = {"source_provider"}
    page = provider | {"limit", "offset", "shape"}
    for module, name in [
        ("dossiers", "dossier"),
        ("textes", "texte"),
        ("articles", "article"),
        ("amendements", "amendement"),
        ("organes", "organe"),
        ("groupes_politiques", "groupe"),
        ("personnes", "personne"),
    ]:
        assert names[f"{module}/{{code_{name}}}"] == provider | {f"code_{name}"}
    assert names["dossiers"] == page
    assert names["textes"] == page | {"code_dossier"}
    assert names["articles"] == page | {"code_dossier", "code_texte"}
    assert names["amendements"] == page | {"code_dossier", "code_texte", "code_article"}
    assert names["organes"] == page | {"type"}
    assert names["groupes_politiques"] == page | {"code_organe", "current"}
    assert names["personnes"] == page | {"code_organe", "code_groupe", "current"}
    assert "code_dossier" in names["search"]


@pytest.fixture
def data_file(tmp_path, compiled_model):
    return model_file(
        tmp_path / "clair.duckdb",
        compiled_model,
        "INSERT INTO dossiers (id, code_dossier, titre, statut) "
        "VALUES (1, 'DLR5L17N1', 'x', 'en_cours')",
    )


def test_open_database_is_read_only(data_file):
    connection = open_database(Settings(_env_file=None, DATA_PATH=data_file))
    try:
        cursor = connection.cursor()
        cursor.execute("USE memory.clair")
        assert cursor.execute("SELECT code_dossier FROM dossiers").fetchall() == [("DLR5L17N1",)]
        with pytest.raises(duckdb.Error, match="read-only"):
            cursor.execute("DELETE FROM lake.dossiers")
        with pytest.raises(duckdb.Error, match="lock"):
            cursor.execute("SET threads = 1")
    finally:
        connection.close()


def test_open_database_secrets_are_parameters(monkeypatch):
    connection = Mock()
    connection.execute.side_effect = [None, None, duckdb.IOException("arrêt après le secret")]
    monkeypatch.setattr(providers.duckdb, "connect", Mock(return_value=connection))
    # Nom de la clé dans le Secret `s3` du namespace.
    monkeypatch.setenv("S3_ACCESS_SECRET_KEY", "se'cret")
    config = Settings(
        _env_file=None,
        DUCKLAKE_DATA_PATH="s3://bucket/o'lac",
        DUCKLAKE_PG_PASSWORD="pg'secret",  # pragma: allowlist secret
        S3_ACCESS_KEY_ID="id",
        S3_ENDPOINT="https://s3.example.org/",
    )
    with pytest.raises(duckdb.IOException):
        open_database(config)
    (s3, s3_params), (pg, pg_params), (attach,) = [
        call.args for call in connection.execute.call_args_list
    ]
    assert "se'cret" not in s3 + pg + attach and "pg'secret" not in s3 + pg + attach
    assert s3_params["secret"] == "se'cret"  # pragma: allowlist secret
    assert (s3_params["endpoint"], s3_params["url_style"]) == ("s3.example.org", "path")
    assert pg_params["password"] == "pg'secret"  # pragma: allowlist secret
    assert attach == (
        "ATTACH 'ducklake:postgres:' AS lake (DATA_PATH 's3://bucket/o''lac/', READ_ONLY)"
    )
    connection.close.assert_called_once()


@pytest.mark.parametrize(
    "options", [{"S3_ENDPOINT": "https://s3.example.org"}, {"S3_REGION": "fr-par"}]
)
def test_open_database_anonymous_s3_secret(monkeypatch, options):
    connection = Mock()
    connection.execute.side_effect = [None, duckdb.IOException("arrêt après le secret")]
    monkeypatch.setattr(providers.duckdb, "connect", Mock(return_value=connection))
    for name in ("S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "S3_ACCESS_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    config = Settings(_env_file=None, DUCKLAKE_DATA_PATH="s3://bucket", **options)
    with pytest.raises(duckdb.IOException):
        open_database(config)
    sql, params = connection.execute.call_args_list[0].args
    assert sql.startswith("CREATE SECRET (TYPE s3")
    assert not {"key_id", "secret"} & params.keys()
    assert params["url_style"] == "path"


def test_create_s3_secret_local_file_without_keys():
    """Fichier local et `.env.example` (endpoint, région, lac S3) : pas de secret, pas d'httpfs."""
    connection = Mock()
    config = Settings(
        _env_file=None,
        DATA_PATH="local.duckdb",
        DUCKLAKE_DATA_PATH="s3://bucket",
        S3_ENDPOINT="s3.example.org",
        S3_REGION="fr-par",
        S3_ACCESS_KEY_ID=None,
        S3_SECRET_ACCESS_KEY=None,
    )
    providers.create_s3_secret(connection, config)
    connection.execute.assert_not_called()


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (duckdb.IOException("S3 injoignable"), 503),
        (duckdb.TransactionException("connexion perdue"), 503),
        (duckdb.Error("Failed to query most recent snapshot for DuckLake: corrupt"), 503),
        (duckdb.CatalogException("Failed to get table list from DuckLake: gone"), 503),
        (duckdb.BinderException("colonne inconnue"), None),
    ],
)
def test_lake_errors_are_unavailability(error, status):
    app = Mock()
    dependency = get_db(Request({"type": "http", "app": app}))
    next(dependency)
    with pytest.raises(HTTPException if status else type(error)) as raised:
        dependency.throw(error)
    if status:
        assert raised.value.status_code == status


def test_open_database_requires_a_source():
    with pytest.raises(ValueError, match="DATA_PATH"):
        open_database(Settings(_env_file=None))


def test_open_database_closes_on_failure(monkeypatch):
    connection = Mock()
    connection.execute.side_effect = duckdb.IOException("bucket absent")
    monkeypatch.setattr(providers.duckdb, "connect", Mock(return_value=connection))
    with pytest.raises(duckdb.IOException):
        open_database(Settings(_env_file=None, DATA_PATH="s3://absent/clair.duckdb"))
    connection.close.assert_called_once()


@pytest.mark.parametrize("failure", ["runtime", "cancelled"])
async def test_lifecycle_and_request_cursors(data_file, failure):
    error_class = get_cancelled_exc_class() if failure == "cancelled" else RuntimeError
    app = main.create_app(Settings(_env_file=None, API_PASSWORD=None, DATA_PATH=data_file))
    with pytest.raises(error_class):
        async with app.router.lifespan_context(app):
            database = app.state.database
            dependency = get_db(Request({"type": "http", "app": app}))
            cursor = next(dependency)
            assert cursor.execute("SELECT current_schema()").fetchall() == [("clair",)]
            dependency.close()
            raise error_class("arrêt simulé")
    assert app.state.database is None
    with pytest.raises(duckdb.ConnectionException):
        database.execute("SELECT 1")


def test_storage_failure_becomes_503(seeded_database):
    request = Request({"type": "http", "app": Mock(state=Mock(database=seeded_database))})
    dependency = get_db(request)
    next(dependency)
    with pytest.raises(HTTPException) as error:
        dependency.throw(duckdb.HTTPException("S3 indisponible"))
    assert error.value.status_code == 503
