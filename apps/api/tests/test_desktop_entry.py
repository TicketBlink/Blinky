from types import SimpleNamespace

import pytest

from app import desktop_entry


def settings(database_url: str = "sqlite:////tmp/blinky-test/blinky.sqlite3", token: str = "x" * 64):
    return SimpleNamespace(
        desktop_mode=True,
        desktop_api_token=token,
        database_url=database_url,
        uploads_directory="/tmp/blinky-test/uploads",
    )


def test_desktop_runtime_requires_desktop_mode(monkeypatch) -> None:
    monkeypatch.setattr(
        desktop_entry,
        "get_settings",
        lambda: SimpleNamespace(desktop_mode=False),
    )
    with pytest.raises(RuntimeError, match="BLINKY_DESKTOP_MODE"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_requires_long_token(monkeypatch) -> None:
    monkeypatch.setattr(desktop_entry, "get_settings", lambda: settings(token="short"))
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "43123")
    with pytest.raises(RuntimeError, match="BLINKY_DESKTOP_TOKEN"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_rejects_non_sqlite_database(monkeypatch) -> None:
    monkeypatch.setattr(
        desktop_entry,
        "get_settings",
        lambda: settings(database_url="postgresql://localhost/blinky"),
    )
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "43123")
    with pytest.raises(RuntimeError, match="SQLite"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_requires_valid_port(monkeypatch) -> None:
    monkeypatch.setattr(desktop_entry, "get_settings", lambda: settings())
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "70000")
    with pytest.raises(RuntimeError, match="TCP port"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_creates_data_directories(tmp_path, monkeypatch) -> None:
    database = tmp_path / "database" / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    monkeypatch.setattr(
        desktop_entry,
        "get_settings",
        lambda: SimpleNamespace(
            desktop_mode=True,
            desktop_api_token="x" * 64,
            database_url=f"sqlite:///{database.as_posix()}",
            uploads_directory=str(uploads),
        ),
    )
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "43123")

    port, uploads_path = desktop_entry.prepare_desktop_runtime()

    assert port == 43123
    assert uploads_path == uploads
    assert database.parent.is_dir()
    assert uploads.is_dir()
