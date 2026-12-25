from types import SimpleNamespace
import time

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


TOKEN = "a" * 64
ORIGIN = "tauri://localhost"


def enable_desktop_mode(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", True)
    monkeypatch.setattr(settings, "desktop_api_token", TOKEN)


def test_shutdown_requires_desktop_token(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    response = TestClient(app).post(
        "/desktop/shutdown",
        headers={"Origin": ORIGIN, "Host": "127.0.0.1"},
    )
    assert response.status_code == 401


def test_shutdown_requests_uvicorn_exit_after_response(monkeypatch) -> None:
    enable_desktop_mode(monkeypatch)
    server = SimpleNamespace(should_exit=False)
    monkeypatch.setattr(app.state, "uvicorn_server", server, raising=False)

    response = TestClient(app).post(
        "/desktop/shutdown",
        headers={
            "Origin": ORIGIN,
            "Host": "127.0.0.1",
            "X-Blinky-Desktop-Token": TOKEN,
        },
    )

    assert response.status_code == 200
    assert response.json() == {"status": "shutting_down"}
    time.sleep(0.35)
    assert server.should_exit is True


def test_shutdown_is_not_available_outside_desktop_mode(monkeypatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", False)
    monkeypatch.setattr(settings, "desktop_api_token", None)

    response = TestClient(app).post("/desktop/shutdown")

    assert response.status_code == 404
