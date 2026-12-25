"""Native desktop sidecar entry point.

The Tauri launcher supplies a loopback port, per-launch token, SQLite URL,
and absolute uploads directory through the environment.
"""

import os
import socket
import sys
from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.desktop_backup import BackupError, apply_pending_restore


def resource_root() -> Path:
    """Return the directory containing bundled Alembic resources."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def prepare_desktop_runtime() -> tuple[int, Path]:
    settings = get_settings()
    if not settings.desktop_mode:
        raise RuntimeError("BLINKY_DESKTOP_MODE must be enabled for the desktop sidecar.")
    if not settings.desktop_api_token or len(settings.desktop_api_token) < 32:
        raise RuntimeError("BLINKY_DESKTOP_TOKEN must contain at least 32 characters.")

    database_url = make_url(settings.database_url)
    if not database_url.drivername.startswith("sqlite") or not database_url.database:
        raise RuntimeError("The desktop sidecar requires a file-backed SQLite DATABASE_URL.")
    database_path = Path(database_url.database).expanduser()
    if not database_path.is_absolute():
        raise RuntimeError("The desktop DATABASE_URL must use an absolute file path.")

    uploads_path = Path(settings.uploads_directory).expanduser()
    if not uploads_path.is_absolute():
        raise RuntimeError("UPLOADS_DIRECTORY must be an absolute path in desktop mode.")

    try:
        port = int(os.environ["BLINKY_DESKTOP_PORT"])
    except (KeyError, ValueError):
        raise RuntimeError("BLINKY_DESKTOP_PORT must be a valid TCP port.") from None
    if not 0 <= port <= 65535:
        raise RuntimeError("BLINKY_DESKTOP_PORT must be between 0 and 65535.")

    database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    uploads_path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "nt":
        os.chmod(database_path.parent, 0o700)
        os.chmod(uploads_path, 0o700)
    return port, uploads_path


def run() -> None:
    port, uploads_path = prepare_desktop_runtime()
    database_url = make_url(get_settings().database_url)
    database_path = Path(database_url.database).expanduser()
    try:
        apply_pending_restore(
            database_path,
            uploads_path,
            database_path.parent / "pending_restore.zip",
        )
    except BackupError as error:
        raise RuntimeError(f"A pending desktop restore could not be applied: {error}") from error

    root = resource_root()
    alembic_config_path = root / "alembic.ini"
    migrations_path = root / "migrations"
    if not alembic_config_path.is_file() or not migrations_path.is_dir():
        raise RuntimeError("Bundled database migration resources are missing.")

    migration_config = Config(str(alembic_config_path))
    migration_config.set_main_option("script_location", str(migrations_path))
    command.upgrade(migration_config, "head")

    # Import the application only after migrations have completed successfully.
    from app.main import app

    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", port))
    listener.listen(2048)
    listener.setblocking(False)
    actual_port = listener.getsockname()[1]
    print(f"BLINKY_API_READY:{actual_port}", flush=True)

    server_config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=actual_port,
        log_level=get_settings().log_level.lower(),
        access_log=False,
        reload=False,
    )
    server = uvicorn.Server(server_config)
    app.state.uvicorn_server = server
    server.run(sockets=[listener])


if __name__ == "__main__":
    run()
