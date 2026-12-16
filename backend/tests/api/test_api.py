"""Tests de l'API FastAPI."""

from fastapi.testclient import TestClient

from backend.api.app.api import app, cors_origins


def test_health_repond_ok():
    reponse = TestClient(app).get("/health")

    assert reponse.status_code == 200
    assert reponse.json() == {"status": "ok"}


def test_cors_origins_ignore_spaces_and_empty_values(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000, https://app.example,")
    assert cors_origins() == ["http://localhost:3000", "https://app.example"]

    monkeypatch.setenv("CORS_ORIGINS", "")
    assert cors_origins() == ["http://localhost:3000"]
