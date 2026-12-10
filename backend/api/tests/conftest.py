from secrets import token_urlsafe

import pytest
from httpx import ASGITransport, AsyncClient

from backend.api.app.core.config import Settings
from backend.api.app.main import create_app


@pytest.fixture(autouse=True)
def no_data_source():
    """Aucune source héritée de l'environnement : les tests ne touchent jamais le vrai lac."""
    # Contexte propre : le `monkeypatch` du test doit être défait avant l'arrêt de l'application.
    with pytest.MonkeyPatch.context() as patch:
        for name in ("DATA_PATH", "DUCKLAKE_DATA_PATH", "DUCKLAKE_CATALOG"):
            patch.delenv(name, raising=False)
        yield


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
