from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.main import app


def test_health_returns_ok() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "blinky-api"}


def test_readiness_checks_database(monkeypatch) -> None:
    test_engine = create_engine("sqlite://")
    monkeypatch.setattr("app.main.engine", test_engine)
    response = TestClient(app).get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}
    test_engine.dispose()
