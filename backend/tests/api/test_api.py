"""Tests de l'API FastAPI."""

from fastapi.testclient import TestClient

from backend.api.app.api import app


def test_health_repond_ok():
    reponse = TestClient(app).get("/health")

    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok"}


def test_le_front_peut_appeler_l_api():
    reponse = TestClient(app).get("/health", headers={"Origin": "http://localhost:3000"})

    assert reponse.headers["access-control-allow-origin"] == "http://localhost:3000"
