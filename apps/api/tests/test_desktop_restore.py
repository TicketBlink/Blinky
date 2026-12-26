import json
import sqlite3
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app
from app.desktop_backup import (
    BackupError,
    apply_pending_restore,
    create_backup_archive,
    validate_backup_archive,
)


def _database(path: Path, storage_filename: str) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        connection.execute("INSERT INTO alembic_version (version_num) VALUES ('0005_local_ai_profiles')")
        connection.execute(
            "CREATE TABLE knowledge_documents (storage_filename TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO knowledge_documents (storage_filename) VALUES (?)",
            (storage_filename,),
        )


def _make_backup(root: Path, document_name: str, document_bytes: bytes) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    database = root / "source.sqlite3"
    uploads = root / "source-uploads"
    uploads.mkdir()
    (uploads / document_name).write_bytes(document_bytes)
    _database(database, document_name)
    archive = root / "source-backup.zip"
    create_backup_archive(database, uploads, archive)
    return archive


def test_restore_validation_extracts_database_and_knowledge_files(tmp_path: Path) -> None:
    name = "a" * 32 + ".pdf"
    backup = _make_backup(tmp_path, name, b"%PDF-1.7\nrestore")
    staging = tmp_path / "staging"

    validate_backup_archive(backup, staging)

    assert (staging / "knowledge" / name).read_bytes() == b"%PDF-1.7\nrestore"
    with sqlite3.connect(staging / "database.sqlite3") as database:
        assert database.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_restore_rejects_modified_file_even_when_zip_is_valid(tmp_path: Path) -> None:
    name = "b" * 32 + ".txt"
    backup = _make_backup(tmp_path, name, b"original")
    tampered = tmp_path / "tampered.zip"
    with zipfile.ZipFile(backup) as source, zipfile.ZipFile(tampered, "w") as target:
        for info in source.infolist():
            data = source.read(info.filename)
            if info.filename == f"knowledge/{name}":
                data = b"modified"
            target.writestr(info.filename, data)

    with pytest.raises(BackupError, match="SHA-256"):
        validate_backup_archive(tampered, tmp_path / "tampered-staging")


def test_restore_rejects_path_traversal_entry(tmp_path: Path) -> None:
    archive = tmp_path / "traversal.zip"
    manifest = {
        "format": "blinky-desktop-backup",
        "format_version": 1,
        "entries": [
            {"path": "../outside.txt", "size_bytes": 1, "sha256": "0" * 64},
            {"path": "database.sqlite3", "size_bytes": 1, "sha256": "0" * 64},
        ],
    }
    with zipfile.ZipFile(archive, "w") as target:
        target.writestr("manifest.json", json.dumps(manifest))
        target.writestr("../outside.txt", b"x")
        target.writestr("database.sqlite3", b"x")

    with pytest.raises(BackupError, match="unsafe"):
        validate_backup_archive(archive, tmp_path / "traversal-staging")


def test_apply_restore_preserves_previous_data_backup(tmp_path: Path) -> None:
    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    current_name = "c" * 32 + ".txt"
    (uploads / current_name).write_bytes(b"current data")
    _database(database, current_name)

    incoming_name = "d" * 32 + ".pdf"
    incoming = _make_backup(tmp_path / "incoming", incoming_name, b"%PDF-1.7\nnew data")
    pending = tmp_path / "pending_restore.zip"
    pending.write_bytes(incoming.read_bytes())
    # A legacy recovery archive must never be silently overwritten.
    legacy_recovery = tmp_path / "pre-restore-backup.zip"
    legacy_recovery.write_bytes(b"keep earlier recovery point")

    applied, safety_backup_created = apply_pending_restore(database, uploads, pending)
    assert applied is True
    assert safety_backup_created is True
    assert not pending.exists()
    assert not (uploads / current_name).exists()
    assert (uploads / incoming_name).read_bytes() == b"%PDF-1.7\nnew data"
    with sqlite3.connect(database) as restored:
        assert restored.execute(
            "SELECT storage_filename FROM knowledge_documents"
        ).fetchone()[0] == incoming_name

    assert legacy_recovery.read_bytes() == b"keep earlier recovery point"
    recovery_points = list(tmp_path.glob("pre-restore-backup-*.zip"))
    assert len(recovery_points) == 1
    with zipfile.ZipFile(recovery_points[0]) as archive:
        assert archive.read(f"knowledge/{current_name}") == b"current data"


def test_restore_upload_requires_desktop_token(monkeypatch, tmp_path: Path) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", True)
    monkeypatch.setattr(settings, "desktop_api_token", "a" * 64)
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path / 'blinky.sqlite3'}")
    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path / "uploads"))

    response = TestClient(app).post(
        "/api/v1/desktop/restore",
        headers={"Origin": "tauri://localhost", "Host": "127.0.0.1"},
        files={"file": ("backup.zip", b"not a backup", "application/zip")},
    )

    assert response.status_code == 401


def test_restore_upload_validates_and_stages_backup(monkeypatch, tmp_path: Path) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "desktop_mode", True)
    monkeypatch.setattr(settings, "desktop_api_token", "b" * 64)
    monkeypatch.setattr(settings, "database_url", f"sqlite:///{tmp_path / 'blinky.sqlite3'}")
    monkeypatch.setattr(settings, "uploads_directory", str(tmp_path / "uploads"))

    source_root = tmp_path / "source"
    source_root.mkdir()
    source_name = "e" * 32 + ".txt"
    backup = _make_backup(source_root, source_name, b"restored content")
    response = TestClient(app).post(
        "/api/v1/desktop/restore",
        headers={
            "Origin": "tauri://localhost",
            "Host": "127.0.0.1",
            "X-Blinky-Desktop-Token": "b" * 64,
        },
        files={"file": ("backup.zip", backup.read_bytes(), "application/zip")},
    )

    assert response.status_code == 200
    assert response.json()["restart_required"] is True
    assert (tmp_path / "pending_restore.zip").is_file()


def test_restore_can_remain_pending_until_startup_migrations_finish(tmp_path: Path) -> None:
    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    current_name = "f" * 32 + ".txt"
    (uploads / current_name).write_bytes(b"existing")
    _database(database, current_name)

    incoming_name = "0" * 32 + ".md"
    incoming = _make_backup(tmp_path / "incoming-pending", incoming_name, b"next version")
    pending = tmp_path / "pending_restore.zip"
    pending.write_bytes(incoming.read_bytes())

    applied, safety_backup_created = apply_pending_restore(
        database, uploads, pending, remove_pending=False
    )

    assert applied is True
    assert safety_backup_created is True
    assert pending.is_file()
    assert (uploads / incoming_name).is_file()


def test_restore_rolls_back_original_files_when_atomic_swap_fails(
    monkeypatch, tmp_path: Path
) -> None:
    import app.desktop_backup as backup_module

    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    current_name = "1" * 32 + ".txt"
    (uploads / current_name).write_bytes(b"keep this data")
    _database(database, current_name)
    original_database = database.read_bytes()

    incoming_name = "2" * 32 + ".pdf"
    incoming = _make_backup(tmp_path / "incoming-rollback", incoming_name, b"%PDF-1.7\nnew")
    pending = tmp_path / "pending_restore.zip"
    pending.write_bytes(incoming.read_bytes())

    real_replace = backup_module.os.replace

    def fail_when_installing_uploads(source, destination):
        if Path(source).name == "knowledge" and Path(destination) == uploads:
            raise OSError("simulated directory replacement failure")
        return real_replace(source, destination)

    monkeypatch.setattr(backup_module.os, "replace", fail_when_installing_uploads)

    with pytest.raises(BackupError, match="original data was restored"):
        apply_pending_restore(database, uploads, pending)

    assert database.read_bytes() == original_database
    assert (uploads / current_name).read_bytes() == b"keep this data"
    assert pending.is_file()


def test_restore_does_not_leave_old_sqlite_sidecars_attached_to_new_database(
    tmp_path: Path,
) -> None:
    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    stale_wal = Path(f"{database}-wal")
    stale_wal.write_bytes(b"stale previous database journal")

    incoming_name = "3" * 32 + ".txt"
    incoming = _make_backup(tmp_path / "incoming-sidecar", incoming_name, b"restored")
    pending = tmp_path / "pending_restore.zip"
    pending.write_bytes(incoming.read_bytes())

    applied, safety_backup_created = apply_pending_restore(database, uploads, pending)

    assert applied is True
    assert safety_backup_created is False
    assert not stale_wal.exists()
    assert database.is_file()
    assert (uploads / incoming_name).read_bytes() == b"restored"



def test_restore_aborts_without_replacing_data_when_safety_backup_fails(
    monkeypatch, tmp_path: Path
) -> None:
    import app.desktop_backup as backup_module

    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    current_name = "4" * 32 + ".txt"
    current_content = b"keep existing customer knowledge"
    (uploads / current_name).write_bytes(current_content)
    _database(database, current_name)
    original_database = database.read_bytes()

    incoming_name = "5" * 32 + ".pdf"
    incoming = _make_backup(tmp_path / "incoming-no-safety", incoming_name, b"%PDF-1.7\\nnew")
    pending = tmp_path / "pending_restore.zip"
    pending.write_bytes(incoming.read_bytes())

    def fail_safety_backup(*args, **kwargs):
        raise BackupError("simulated inability to create recovery point")

    monkeypatch.setattr(backup_module, "create_backup_archive", fail_safety_backup)

    with pytest.raises(BackupError, match="safety backup.*cancelled"):
        apply_pending_restore(database, uploads, pending)

    assert database.read_bytes() == original_database
    assert (uploads / current_name).read_bytes() == current_content
    assert not (uploads / incoming_name).exists()
    assert pending.is_file()
    assert list(tmp_path.glob("pre-restore-backup-*.zip")) == []
