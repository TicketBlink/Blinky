from types import SimpleNamespace

import pytest

import desktop_entry


def settings(tmp_path, database_url: str | None = None, token: str = "x" * 64):
    return SimpleNamespace(
        desktop_mode=True,
        desktop_api_token=token,
        database_url=database_url or f"sqlite:///{(tmp_path / 'database' / 'blinky.sqlite3').as_posix()}",
        uploads_directory=str(tmp_path / "uploads"),
    )


def test_desktop_runtime_requires_desktop_mode(monkeypatch) -> None:
    monkeypatch.setattr(
        desktop_entry,
        "get_settings",
        lambda: SimpleNamespace(desktop_mode=False),
    )
    with pytest.raises(RuntimeError, match="BLINKY_DESKTOP_MODE"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_requires_long_token(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(desktop_entry, "get_settings", lambda: settings(tmp_path, token="short"))
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "43123")
    with pytest.raises(RuntimeError, match="BLINKY_DESKTOP_TOKEN"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_rejects_non_sqlite_database(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(
        desktop_entry,
        "get_settings",
        lambda: settings(tmp_path, database_url="postgresql://localhost/blinky"),
    )
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "43123")
    with pytest.raises(RuntimeError, match="SQLite"):
        desktop_entry.prepare_desktop_runtime()


def test_desktop_runtime_rejects_out_of_range_port(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(desktop_entry, "get_settings", lambda: settings(tmp_path))
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "70000")
    with pytest.raises(RuntimeError, match="TCP port"):
        desktop_entry.prepare_desktop_runtime()



def test_desktop_runtime_accepts_ephemeral_port_zero(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(desktop_entry, "get_settings", lambda: settings(tmp_path))
    monkeypatch.setenv("BLINKY_DESKTOP_PORT", "0")

    port, _uploads_path = desktop_entry.prepare_desktop_runtime()

    assert port == 0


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
