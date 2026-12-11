from pathlib import Path
from secrets import token_urlsafe

import duckdb
import pytest
from httpx import ASGITransport, AsyncClient

from backend.api.app.core.config import Settings
from backend.api.app.main import create_app
from backend.api.app.providers import open_database
from pipeline.compile import compiled_sql

ROOT = Path(__file__).resolve().parents[3]
MODEL_BLOCKS = ROOT / "pipeline/sql/20_model/legal"
SEED = Path(__file__).with_name("seed.sql")


def compile_model(out_dir: Path) -> Path:
    """Compile les blocs du modèle en un fichier SQL (rien de généré n'est versionné)."""
    return compiled_sql(MODEL_BLOCKS, out_dir)


@pytest.fixture(scope="session")
def compiled_model(tmp_path_factory):
    return compile_model(tmp_path_factory.mktemp("model"))


def model_file(path: Path, model: Path, *scripts: str) -> str:
    """Fichier DuckDB au modèle compilé, rempli par `scripts`."""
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
    """Base au modèle réel compilé, remplie de données synthétiques, ouverte comme par l'API."""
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
def database(application, seeded_database, monkeypatch):
    """Branche la base synthétique à l'application, à la place de DATA_PATH."""
    monkeypatch.setattr(application.state, "database", seeded_database)
    return seeded_database
