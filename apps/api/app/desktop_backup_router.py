from pathlib import Path
import os
import tempfile

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from sqlalchemy.engine import make_url

from app.core.config import get_settings
from app.desktop_backup import (
    MAX_BACKUP_BYTES,
    BackupError,
    create_backup_archive,
    validate_backup_archive,
)

router = APIRouter(tags=["desktop"])


def _desktop_storage_paths() -> tuple[Path, Path]:
    settings = get_settings()
    database_url = make_url(settings.database_url)
    if not database_url.drivername.startswith("sqlite") or not database_url.database:
        raise HTTPException(status_code=409, detail="This operation requires desktop SQLite mode.")
    database_path = Path(database_url.database).expanduser()
    uploads_directory = Path(settings.uploads_directory).expanduser()
    if not database_path.is_absolute() or not uploads_directory.is_absolute():
        raise HTTPException(status_code=409, detail="Desktop storage paths must be absolute.")
    if database_path.parent.resolve() != uploads_directory.parent.resolve():
        raise HTTPException(status_code=409, detail="Desktop database and knowledge storage must share the app-data directory.")
    if database_path.is_symlink() or uploads_directory.is_symlink():
        raise HTTPException(status_code=409, detail="Desktop storage paths must not be symbolic links.")
    return database_path, uploads_directory


@router.get("/desktop/backup", response_class=FileResponse)
def download_desktop_backup() -> FileResponse:
    if not get_settings().desktop_mode:
        raise HTTPException(status_code=404, detail="Not found.")
    database_path, uploads_directory = _desktop_storage_paths()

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


@router.post("/desktop/restore")
async def upload_desktop_restore(file: UploadFile = File(...)) -> dict[str, object]:
    if not get_settings().desktop_mode:
        raise HTTPException(status_code=404, detail="Not found.")
    database_path, _uploads_directory = _desktop_storage_paths()
    app_data = database_path.parent
    pending_path = app_data / "pending_restore.zip"
    if pending_path.exists() or pending_path.is_symlink():
        raise HTTPException(
            status_code=409,
            detail="A restore is already pending. Restart Blinky before uploading another backup.",
        )

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".blinky-restore-upload-", suffix=".zip", dir=app_data
    )
    temporary_path = Path(temporary_name)
    total_size = 0
    try:
        with os.fdopen(descriptor, "wb") as destination:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)
                if total_size > MAX_BACKUP_BYTES:
                    raise HTTPException(status_code=413, detail="The backup exceeds the 2 GiB safety limit.")
                destination.write(chunk)
        if total_size == 0:
            raise HTTPException(status_code=400, detail="The selected backup file is empty.")

        with tempfile.TemporaryDirectory(prefix=".blinky-restore-check-", dir=app_data) as check_directory:
            validate_backup_archive(temporary_path, Path(check_directory) / "staging")

        try:
            # Hard-link publication is atomic and refuses to replace an existing pending restore.
            os.link(temporary_path, pending_path)
        except FileExistsError:
            raise HTTPException(status_code=409, detail="A restore is already pending.") from None
        temporary_path.unlink(missing_ok=True)
        return {
            "status": "validated_pending_restart",
            "restart_required": True,
            "message": "Backup validated. Close and reopen Blinky to apply the restore.",
        }
    except BackupError as error:
        raise HTTPException(status_code=400, detail=str(error)) from None
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="The restore backup could not be staged.") from None
    finally:
        temporary_path.unlink(missing_ok=True)
        await file.close()
