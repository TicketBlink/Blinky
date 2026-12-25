import hashlib
import json
import sqlite3
import zipfile
from pathlib import Path

import pytest

from app.desktop_backup import BackupError, create_backup_archive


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
