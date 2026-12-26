from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app, validate_deployment_security


TOKEN = "a" * 64
ORIGIN = "tauri://localhost"


def enable_desktop_mode(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", True)
    monkeypatch.setattr(settings, "desktop_api_token", TOKEN)


def test_desktop_mode_rejects_missing_token(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    response = TestClient(app).get("/health", headers={"Origin": ORIGIN, "Host": "127.0.0.1"})
    assert response.status_code == 401


def test_desktop_mode_rejects_wrong_token(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    response = TestClient(app).get(
        "/health",
        headers={"Origin": ORIGIN, "Host": "127.0.0.1", "X-Blinky-Desktop-Token": "wrong"},
    )
    assert response.status_code == 401


def test_desktop_mode_rejects_browser_origin(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    response = TestClient(app).get(
        "/health",
        headers={
            "Origin": "https://attacker.example",
            "Host": "127.0.0.1",
            "X-Blinky-Desktop-Token": TOKEN,
        },
    )
    assert response.status_code == 403


def test_desktop_mode_rejects_non_loopback_host(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    response = TestClient(app).get(
        "/health",
        headers={"Origin": ORIGIN, "Host": "example.com", "X-Blinky-Desktop-Token": TOKEN},
    )
    assert response.status_code == 403


def test_desktop_mode_accepts_valid_desktop_request(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    response = TestClient(app).get(
        "/health",
        headers={"Origin": ORIGIN, "Host": "127.0.0.1", "X-Blinky-Desktop-Token": TOKEN},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_non_desktop_mode_keeps_local_development_access(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", False)
    monkeypatch.setattr(settings, "desktop_api_token", None)
    response = TestClient(app).get("/health")
    assert response.status_code == 200


def test_desktop_development_allows_only_local_next_origin(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", True)
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "desktop_api_token", TOKEN)
    response = TestClient(app).get(
        "/health",
        headers={
            "Origin": "http://localhost:3000",
            "Host": "127.0.0.1",
            "X-Blinky-Desktop-Token": TOKEN,
        },
    )
    assert response.status_code == 200


def test_browser_mode_rejects_untrusted_origin(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", False)
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "cors_origins", ["http://127.0.0.1:3000", "http://localhost:3000"])
    response = TestClient(app).post(
        "/api/v1/scenarios",
        headers={"Origin": "https://attacker.example", "Sec-Fetch-Site": "cross-site"},
        json={
            "title": "Cross-site attempt",
            "customer_goal": "Try to alter local data",
            "opening_message": "Hello",
            "expected_behavior": "Do not create a scenario.",
        },
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-site requests are not allowed."


def test_browser_mode_rejects_unapproved_origin_even_without_fetch_metadata(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", False)
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "cors_origins", ["http://127.0.0.1:3000", "http://localhost:3000"])
    response = TestClient(app).get("/health", headers={"Origin": "https://attacker.example"})
    assert response.status_code == 403


def test_browser_mode_accepts_configured_local_origin(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", False)
    monkeypatch.setattr(settings, "environment", "development")
    monkeypatch.setattr(settings, "cors_origins", ["http://127.0.0.1:3000", "http://localhost:3000"])
    response = TestClient(app).get("/health", headers={"Origin": "http://127.0.0.1:3000", "Sec-Fetch-Site": "same-site"})
    assert response.status_code == 200


def test_production_server_mode_fails_closed() -> None:
    class Config:
        environment = "production"
        desktop_mode = False

    try:
        validate_deployment_security(Config())
    except RuntimeError as exc:
        assert "authentication and workspace isolation" in str(exc)
    else:
        raise AssertionError("Unauthenticated production server mode must not start.")


def test_production_desktop_mode_remains_allowed() -> None:
    class Config:
        environment = "production"
        desktop_mode = True

    validate_deployment_security(Config())


def test_development_browser_mode_remains_allowed() -> None:
    class Config:
        environment = "development"
        desktop_mode = False

    validate_deployment_security(Config())
