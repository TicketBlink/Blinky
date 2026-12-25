from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "blinky-api"}


def test_readiness_is_explicit_about_database_check() -> None:
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "not_checked"
