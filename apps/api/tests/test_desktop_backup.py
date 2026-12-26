import hashlib
import json
import sqlite3
import zipfile
from pathlib import Path

import pytest

import app.desktop_backup as desktop_backup
from app.desktop_backup import BackupError, apply_pending_restore, create_backup_archive


def _database(path: Path, storage_filename: str) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE knowledge_documents (storage_filename TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO knowledge_documents (storage_filename) VALUES (?)",
            (storage_filename,),
        )


def test_backup_contains_consistent_database_documents_and_hash_manifest(tmp_path: Path) -> None:
    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    document_name = "a" * 32 + ".pdf"
    document_bytes = b"%PDF-1.7\nbackup test"
    (uploads / document_name).write_bytes(document_bytes)
    _database(database, document_name)
    destination = tmp_path / "backup.zip"

    create_backup_archive(database, uploads, destination)

    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["format"] == "blinky-desktop-backup"
        assert manifest["format_version"] == 1
        assert archive.read(f"knowledge/{document_name}") == document_bytes
        database_bytes = archive.read("database.sqlite3")
        restored_database = tmp_path / "restored.sqlite3"
        restored_database.write_bytes(database_bytes)
        with sqlite3.connect(restored_database) as restored:
            assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert restored.execute(
                "SELECT storage_filename FROM knowledge_documents"
            ).fetchone()[0] == document_name
        for entry in manifest["entries"]:
            payload = archive.read(entry["path"])
            assert len(payload) == entry["size_bytes"]
            assert hashlib.sha256(payload).hexdigest() == entry["sha256"]


def test_backup_rejects_missing_referenced_knowledge_file(tmp_path: Path) -> None:
    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    _database(database, "b" * 32 + ".pdf")

    with pytest.raises(BackupError, match="missing or unsafe"):
        create_backup_archive(database, uploads, tmp_path / "backup.zip")


def test_backup_rejects_unsafe_storage_filename(tmp_path: Path) -> None:
    database = tmp_path / "blinky.sqlite3"
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    _database(database, "../outside.pdf")

    with pytest.raises(BackupError, match="unsafe knowledge-file reference"):
        create_backup_archive(database, uploads, tmp_path / "backup.zip")



def test_incomplete_restore_rollback_preserves_remaining_recovery_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    app_data = tmp_path / "app-data"
    app_data.mkdir()
    database = app_data / "blinky.sqlite3"
    uploads = app_data / "uploads"
    uploads.mkdir()
    old_name = "a" * 32 + ".pdf"
    new_name = "b" * 32 + ".pdf"
    (uploads / old_name).write_bytes(b"old knowledge")
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE alembic_version (version_num TEXT)")
        connection.execute("CREATE TABLE knowledge_documents (storage_filename TEXT NOT NULL)")
        connection.execute(
            "INSERT INTO knowledge_documents (storage_filename) VALUES (?)", (old_name,)
        )

    replacement_database = tmp_path / "replacement.sqlite3"
    replacement_uploads = tmp_path / "replacement-uploads"
    replacement_uploads.mkdir()
    (replacement_uploads / new_name).write_bytes(b"new knowledge")
    with sqlite3.connect(replacement_database) as connection:
        connection.execute("CREATE TABLE alembic_version (version_num TEXT)")
        connection.execute("CREATE TABLE knowledge_documents (storage_filename TEXT NOT NULL)")
        connection.execute(
            "INSERT INTO knowledge_documents (storage_filename) VALUES (?)", (new_name,)
        )
    pending = app_data / "pending-restore.zip"
    create_backup_archive(replacement_database, replacement_uploads, pending)

    real_replace = desktop_backup.os.replace

    def fail_install_and_rollback(source: Path, destination: Path) -> None:
        source_path = Path(source)
        if source_path.name == "knowledge" and source_path.parent.name == "staging":
            raise OSError("simulated failure installing restored uploads")
        if source_path.name == "previous-uploads":
            raise OSError("simulated failure restoring original uploads")
        real_replace(source, destination)

    monkeypatch.setattr(desktop_backup.os, "replace", fail_install_and_rollback)

    with pytest.raises(BackupError, match="Recovery files were preserved"):
        apply_pending_restore(database, uploads, pending)

    recovery_directories = list(app_data.glob(".blinky-restore-*"))
    assert len(recovery_directories) == 1
    preserved_uploads = recovery_directories[0] / "previous-uploads"
    assert (preserved_uploads / old_name).read_bytes() == b"old knowledge"
    assert database.is_file()
    assert pending.is_file()
