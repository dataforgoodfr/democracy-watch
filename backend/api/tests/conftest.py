from pathlib import Path
from secrets import token_urlsafe

import duckdb
import pytest
from httpx import ASGITransport, AsyncClient

from backend.api.app.core.config import Settings
from backend.api.app.main import create_app
from backend.api.app.providers import MODEL_SCHEMA, open_database

SEED = Path(__file__).with_name("seed.sql")


@pytest.fixture(scope="session")
def compiled_model():
    """Schéma généré du modèle, celui que l'API rejoue (sans contraintes)."""
    return MODEL_SCHEMA


def model_file(path: Path, model: Path, *scripts: str) -> str:
    """Fichier DuckDB au schéma du modèle, rempli par `scripts`."""
    with duckdb.connect(path) as connection:
        connection.execute(model.read_text())
        for script in scripts:
            connection.execute(script)
    return str(path)


@pytest.fixture(autouse=True)
def no_data_source():
    """Aucune source héritée de l'environnement : les tests ne touchent jamais le vrai lac."""
    # Contexte propre : le `monkeypatch` du test doit être défait avant l'arrêt de l'application.
    with pytest.MonkeyPatch.context() as patch:
        for name in ("DATA_PATH", "DUCKLAKE_DATA_PATH", "DUCKLAKE_CATALOG"):
            patch.delenv(name, raising=False)
        yield


@pytest.fixture(scope="session")
def seeded_database(compiled_model, tmp_path_factory):
    """Base au schéma du modèle, remplie de données synthétiques, ouverte comme par l'API."""
    path = model_file(
        tmp_path_factory.mktemp("data") / "clair.duckdb", compiled_model, SEED.read_text()
    )
    connection = open_database(Settings(_env_file=None, DATA_PATH=path))
    yield connection
    connection.close()


@pytest.fixture
async def application():
    config = Settings(_env_file=None, DATA_PATH=None, API_PASSWORD=token_urlsafe(32))
    app = create_app(config)
    async with app.router.lifespan_context(app):
        yield app


@pytest.fixture
async def client(application):
    password = application.state.settings.API_PASSWORD.get_secret_value()
    async with AsyncClient(
        transport=ASGITransport(app=application, raise_app_exceptions=False),
        base_url="http://test",
        headers={"Authorization": f"Bearer {password}"},
    ) as client:
        yield client


@pytest.fixture
def database(application, seeded_database):
    """Branche la base synthétique à l'application, à la place de DATA_PATH."""
    application.state.database = seeded_database
    yield seeded_database
    # Débrancher avant l'arrêt de l'application : elle fermerait la base partagée.
    application.state.database = None
