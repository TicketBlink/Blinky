from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

MAX_BACKUP_BYTES = 2 * 1024 * 1024 * 1024
ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv"}


class BackupError(ValueError):
    """Raised when a consistent, complete desktop backup cannot be created."""


def _copy_to_archive(archive: zipfile.ZipFile, source_path: Path, archive_name: str) -> dict:
    digest = hashlib.sha256()
    size = 0
    with source_path.open("rb") as source, archive.open(archive_name, "w") as target:
        while chunk := source.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_BACKUP_BYTES:
                raise BackupError("The backup exceeds the 2 GiB safety limit.")
            digest.update(chunk)
            target.write(chunk)
    return {"path": archive_name, "size_bytes": size, "sha256": digest.hexdigest()}


def create_backup_archive(database_path: Path, uploads_directory: Path, destination: Path) -> None:
    """Create a SQLite-consistent ZIP backup containing referenced knowledge files."""
    if database_path.is_symlink() or uploads_directory.is_symlink():
        raise BackupError("Desktop storage paths must not be symbolic links.")
    database_path = database_path.expanduser().resolve()
    uploads_directory = uploads_directory.expanduser().resolve()
    if not database_path.is_file():
        raise BackupError("The desktop database is missing or is not a regular file.")
    if not uploads_directory.is_dir():
        raise BackupError("The knowledge storage directory is missing or unsafe.")

    with tempfile.TemporaryDirectory(prefix="blinky-backup-") as temporary_directory:
        snapshot_path = Path(temporary_directory) / "database.sqlite3"
        database_uri = database_path.as_uri() + "?mode=ro"
        try:
            with closing(sqlite3.connect(database_uri, uri=True, timeout=30)) as source:
                with closing(sqlite3.connect(snapshot_path)) as snapshot:
                    source.backup(snapshot)
                    integrity = snapshot.execute("PRAGMA integrity_check").fetchone()
                    if not integrity or integrity[0] != "ok":
                        raise BackupError("The database snapshot failed its integrity check.")
                    rows = snapshot.execute(
                        "SELECT storage_filename FROM knowledge_documents ORDER BY storage_filename"
                    ).fetchall()
        except sqlite3.Error as error:
            raise BackupError("The database could not be safely backed up.") from error

        document_paths: list[tuple[Path, str]] = []
        total_size = snapshot_path.stat().st_size
        if total_size > MAX_BACKUP_BYTES:
            raise BackupError("The backup exceeds the 2 GiB safety limit.")
        for (storage_filename,) in rows:
            if (
                not isinstance(storage_filename, str)
                or Path(storage_filename).name != storage_filename
                or "/" in storage_filename
                or "\\" in storage_filename
                or Path(storage_filename).suffix.lower() not in ALLOWED_DOCUMENT_EXTENSIONS
            ):
                raise BackupError("The database contains an unsafe knowledge-file reference.")
            source_path = uploads_directory / storage_filename
            if source_path.is_symlink() or not source_path.is_file():
                raise BackupError("A knowledge file referenced by the database is missing or unsafe.")
            total_size += source_path.stat().st_size
            if total_size > MAX_BACKUP_BYTES:
                raise BackupError("The backup exceeds the 2 GiB safety limit.")
            document_paths.append((source_path, f"knowledge/{storage_filename}"))

        destination.parent.mkdir(parents=True, exist_ok=True)
        manifest_entries = []
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            manifest_entries.append(_copy_to_archive(archive, snapshot_path, "database.sqlite3"))
            for source_path, archive_name in document_paths:
                manifest_entries.append(_copy_to_archive(archive, source_path, archive_name))
            manifest = {
                "format": "blinky-desktop-backup",
                "format_version": 1,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "entries": manifest_entries,
            }
            archive.writestr(
                "manifest.json",
                json.dumps(manifest, sort_keys=True, separators=(",", ":")),
            )
