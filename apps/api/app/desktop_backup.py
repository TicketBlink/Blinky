from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

MAX_BACKUP_BYTES = 2 * 1024 * 1024 * 1024
MAX_BACKUP_ENTRIES = 10_002
MAX_MANIFEST_BYTES = 1024 * 1024
STORAGE_NAME_PATTERN = re.compile(r"^[0-9a-f]{32}\.(pdf|docx|txt|md|csv)$")


class BackupError(ValueError):
    """Raised when a consistent, complete desktop backup cannot be created or restored."""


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
                or not STORAGE_NAME_PATTERN.fullmatch(storage_filename)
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


def validate_backup_archive(archive_path: Path, extraction_directory: Path) -> None:
    """Validate a backup completely and extract it into a new private staging directory."""
    if archive_path.is_symlink() or not archive_path.is_file():
        raise BackupError("The selected backup file is missing or unsafe.")
    if extraction_directory.is_symlink():
        raise BackupError("The restore staging directory must not be a symbolic link.")
    extraction_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not extraction_directory.is_dir():
        raise BackupError("The restore staging path is not a directory.")
    if any(extraction_directory.iterdir()):
        raise BackupError("The restore staging directory must be empty.")

    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            infos = archive.infolist()
            if len(infos) < 2 or len(infos) > MAX_BACKUP_ENTRIES:
                raise BackupError("The backup contains an invalid number of entries.")
            info_by_name = {}
            for info in infos:
                name = info.filename
                mode = info.external_attr >> 16
                file_type = stat.S_IFMT(mode)
                if (
                    name in info_by_name
                    or info.is_dir()
                    or name.startswith("/")
                    or "\\" in name
                    or any(part in {"", ".", ".."} for part in name.split("/"))
                    or file_type not in (0, stat.S_IFREG)
                    or (info.flag_bits & 0x1)
                ):
                    raise BackupError("The backup contains duplicate, unsafe, or unsupported entries.")
                info_by_name[name] = info

            manifest_info = info_by_name.get("manifest.json")
            if manifest_info is None or manifest_info.file_size > MAX_MANIFEST_BYTES:
                raise BackupError("The backup manifest is missing or too large.")
            try:
                manifest = json.loads(archive.read(manifest_info))
            except (UnicodeDecodeError, json.JSONDecodeError, zipfile.BadZipFile):
                raise BackupError("The backup manifest is invalid.") from None
            if (
                not isinstance(manifest, dict)
                or manifest.get("format") != "blinky-desktop-backup"
                or manifest.get("format_version") != 1
                or not isinstance(manifest.get("entries"), list)
                or len(manifest["entries"]) > MAX_BACKUP_ENTRIES - 1
            ):
                raise BackupError("The backup format is not supported.")

            declared = {}
            total_size = 0
            document_names = set()
            for entry in manifest["entries"]:
                if not isinstance(entry, dict):
                    raise BackupError("The backup manifest contains an invalid entry.")
                name = entry.get("path")
                size = entry.get("size_bytes")
                digest = entry.get("sha256")
                if (
                    not isinstance(name, str)
                    or name in declared
                    or not isinstance(size, int)
                    or isinstance(size, bool)
                    or size < 0
                    or not isinstance(digest, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", digest)
                ):
                    raise BackupError("The backup manifest contains invalid file metadata.")
                if name == "database.sqlite3":
                    pass
                elif name.startswith("knowledge/"):
                    storage_name = name.removeprefix("knowledge/")
                    if not STORAGE_NAME_PATTERN.fullmatch(storage_name):
                        raise BackupError("The backup contains an unsafe knowledge-file path.")
                    document_names.add(storage_name)
                else:
                    raise BackupError("The backup contains an unexpected file path.")
                info = info_by_name.get(name)
                if info is None or info.file_size != size:
                    raise BackupError("A backup entry is missing or has an unexpected size.")
                total_size += size
                if total_size > MAX_BACKUP_BYTES:
                    raise BackupError("The backup exceeds the 2 GiB safety limit.")
                declared[name] = entry

            if (
                "database.sqlite3" not in declared
                or set(info_by_name) != set(declared) | {"manifest.json"}
                or len(document_names) != len([name for name in declared if name.startswith("knowledge/")])
            ):
                raise BackupError("The backup is incomplete or contains unexpected files.")

            for name, entry in declared.items():
                target = extraction_directory / name
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                digest = hashlib.sha256()
                size = 0
                try:
                    with archive.open(info_by_name[name], "r") as source, target.open("xb") as output:
                        while chunk := source.read(1024 * 1024):
                            size += len(chunk)
                            if size > entry["size_bytes"] or size > MAX_BACKUP_BYTES:
                                raise BackupError("A backup entry exceeded its declared size.")
                            digest.update(chunk)
                            output.write(chunk)
                except (OSError, zipfile.BadZipFile, RuntimeError):
                    raise BackupError("A backup entry could not be safely extracted.") from None
                if size != entry["size_bytes"] or digest.hexdigest() != entry["sha256"]:
                    raise BackupError("A backup entry failed its SHA-256 integrity check.")
    except (zipfile.BadZipFile, OSError):
        raise BackupError("The selected file is not a valid readable Blinky backup.") from None

    database_path = extraction_directory / "database.sqlite3"
    knowledge_directory = extraction_directory / "knowledge"
    knowledge_directory.mkdir(mode=0o700, exist_ok=True)
    try:
        with closing(sqlite3.connect(database_path.as_uri() + "?mode=ro", uri=True)) as database:
            integrity = database.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise BackupError("The restored database failed its integrity check.")
            tables = {
                row[0]
                for row in database.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if not {"alembic_version", "knowledge_documents"}.issubset(tables):
                raise BackupError("The backup database is missing required Blinky tables.")
            rows = database.execute(
                "SELECT storage_filename FROM knowledge_documents"
            ).fetchall()
    except sqlite3.Error:
        raise BackupError("The backup does not contain a valid Blinky database.") from None

    referenced_names = set()
    for (name,) in rows:
        if not isinstance(name, str) or not STORAGE_NAME_PATTERN.fullmatch(name):
            raise BackupError("The backup database contains an unsafe knowledge-file reference.")
        referenced_names.add(name)
    if len(referenced_names) != len(rows):
        raise BackupError("The backup database contains duplicate knowledge-file references.")
    extracted_names = {path.name for path in knowledge_directory.iterdir() if path.is_file()}
    if referenced_names != extracted_names:
        raise BackupError("The backup database and knowledge files do not match.")


def apply_pending_restore(
    database_path: Path,
    uploads_directory: Path,
    pending_archive: Path,
    *,
    remove_pending: bool = True,
) -> tuple[bool, bool]:
    """Apply a validated restore before the desktop API opens its database."""
    if not pending_archive.exists() and not pending_archive.is_symlink():
        return False, False
    if database_path.parent.is_symlink():
        raise BackupError("The desktop app-data directory must not be a symbolic link.")
    app_data = database_path.parent.resolve()
    if (
        pending_archive.is_symlink()
        or pending_archive.parent.resolve() != app_data
        or database_path.is_symlink()
        or uploads_directory.is_symlink()
        or uploads_directory.parent.resolve() != app_data
    ):
        raise BackupError("Desktop restore paths are unsafe.")
    sidecar_paths = [Path(f"{database_path}{suffix}") for suffix in ("-wal", "-shm", "-journal")]
    if any(path.is_symlink() or (path.exists() and not path.is_file()) for path in sidecar_paths):
        raise BackupError("SQLite journal and sidecar paths are unsafe.")

    if database_path.exists() and not database_path.is_file():
        raise BackupError("The desktop database path is not a regular file.")
    if uploads_directory.exists() and not uploads_directory.is_dir():
        raise BackupError("The desktop knowledge path is not a directory.")

    safety_backup_created = False
    temporary_directory = Path(tempfile.mkdtemp(prefix=".blinky-restore-", dir=app_data))
    preserve_recovery_directory = False
    try:
        staging = temporary_directory / "staging"
        staging.mkdir(mode=0o700)
        validate_backup_archive(pending_archive, staging)

        if database_path.exists() and uploads_directory.is_dir():
            with closing(sqlite3.connect(database_path.as_uri() + "?mode=ro", uri=True)) as current:
                tables = {
                    row[0]
                    for row in current.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
            if "knowledge_documents" in tables:
                # Existing Blinky data must have a recoverable checkpoint before
                # any destructive replacement. If it is incomplete or cannot be
                # archived, stop and leave the current files and pending restore intact.
                safety_backup = temporary_directory / "pre-restore-backup.zip"
                try:
                    create_backup_archive(database_path, uploads_directory, safety_backup)
                    recovery_name = (
                        "pre-restore-backup-"
                        + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
                        + ".zip"
                    )
                    recovery_path = app_data / recovery_name
                    os.link(safety_backup, recovery_path)
                    safety_backup_created = True
                except (sqlite3.Error, BackupError, OSError):
                    raise BackupError(
                        "A safety backup of the current data could not be created. "
                        "Restore was cancelled; the existing data and pending backup were kept."
                    ) from None

        old_database = temporary_directory / "previous.sqlite3"
        old_uploads = temporary_directory / "previous-uploads"
        moved_database = False
        moved_uploads = False
        installed_database = False
        installed_uploads = False
        moved_sidecars: list[tuple[Path, Path]] = []
        try:
            if database_path.exists():
                os.replace(database_path, old_database)
                moved_database = True
            if uploads_directory.exists():
                os.replace(uploads_directory, old_uploads)
                moved_uploads = True
            for sidecar in sidecar_paths:
                if sidecar.exists():
                    previous_sidecar = temporary_directory / (
                        f"previous{sidecar.name.removeprefix(database_path.name)}"
                    )
                    os.replace(sidecar, previous_sidecar)
                    moved_sidecars.append((previous_sidecar, sidecar))
            os.replace(staging / "database.sqlite3", database_path)
            installed_database = True
            os.replace(staging / "knowledge", uploads_directory)
            installed_uploads = True
        except Exception as error:
            try:
                if installed_uploads and uploads_directory.exists():
                    shutil.rmtree(uploads_directory)
                if installed_database and database_path.exists():
                    database_path.unlink()
                if moved_database and old_database.exists():
                    os.replace(old_database, database_path)
                if moved_uploads and old_uploads.exists():
                    os.replace(old_uploads, uploads_directory)
                for previous_sidecar, original_sidecar in reversed(moved_sidecars):
                    if previous_sidecar.exists():
                        os.replace(previous_sidecar, original_sidecar)
            except Exception:
                # Do not let temporary-directory cleanup delete the only remaining
                # copy of files that automatic rollback could not put back.
                preserve_recovery_directory = True
                raise BackupError(
                    "Restore failed and automatic rollback was incomplete. "
                    f"Recovery files were preserved at: {temporary_directory}. "
                    "Do not delete this folder; keep the pending backup file."
                ) from None
            raise BackupError("Restore could not be applied; the original data was restored.") from error

        if remove_pending:
            pending_archive.unlink(missing_ok=True)
        return True, safety_backup_created
    finally:
        if not preserve_recovery_directory:
            shutil.rmtree(temporary_directory, ignore_errors=True)
