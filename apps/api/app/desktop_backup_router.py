from pathlib import Path
import os
import tempfile

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.desktop_backup import BackupError, create_backup_archive

router = APIRouter(tags=["desktop"])


@router.get("/desktop/backup", response_class=FileResponse)
def download_desktop_backup() -> FileResponse:
    settings = get_settings()
    if not settings.desktop_mode:
        raise HTTPException(status_code=404, detail="Not found.")

    database_url = make_url(settings.database_url)
    if not database_url.drivername.startswith("sqlite") or not database_url.database:
        raise HTTPException(status_code=409, detail="Backups are currently supported only in desktop SQLite mode.")

    database_path = Path(database_url.database).expanduser()
    uploads_directory = Path(settings.uploads_directory).expanduser()
    if not database_path.is_absolute() or not uploads_directory.is_absolute():
        raise HTTPException(status_code=409, detail="Desktop storage paths must be absolute.")

    descriptor, temporary_name = tempfile.mkstemp(prefix="blinky-backup-", suffix=".zip")
    os.close(descriptor)
    archive_path = Path(temporary_name)
    try:
        create_backup_archive(database_path, uploads_directory, archive_path)
    except BackupError as error:
        archive_path.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail=str(error)) from None
    except Exception:
        archive_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="The backup could not be created.") from None

    return FileResponse(
        path=archive_path,
        media_type="application/zip",
        filename="blinky-backup.zip",
        background=BackgroundTask(lambda: archive_path.unlink(missing_ok=True)),
    )
