"""Tests de l'API FastAPI."""

from api.app.api import app
from fastapi.testclient import TestClient


def test_health_repond_ok():
    reponse = TestClient(app).get("/health")

    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok"}
