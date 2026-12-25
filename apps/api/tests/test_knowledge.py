from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.knowledge import models  # noqa: F401
from app.knowledge.router import get_upload_directory
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client(tmp_path: Path):
    Base.metadata.create_all(bind=engine)

    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_upload_directory] = lambda: tmp_path / "uploads"
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_list_knowledge_documents_starts_empty(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge/documents")
    assert response.status_code == 200
    assert response.json() == []


def test_upload_extracts_markdown_and_detail_returns_text(client: TestClient) -> None:
    text = "# Returns\nReturns are accepted within 30 days."
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("returns.md", (text).encode(), "text/markdown")},
    )
    assert response.status_code == 201
    saved = response.json()
    assert saved["original_filename"] == "returns.md"
    assert saved["processing_status"] == "processed"
    assert saved["extracted_characters"] == len(text)
    detail = client.get(f"/api/v1/knowledge/documents/{saved['id']}")
    assert detail.status_code == 200
    assert detail.json()["extracted_text"] == text


def test_csv_is_extracted_as_tab_separated_text(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("faq.csv", b"question,answer\nWhere is my order?,Track it online.", "text/csv")},
    )
    assert response.status_code == 201
    detail = client.get(f"/api/v1/knowledge/documents/{response.json()['id']}").json()
    assert detail["processing_status"] == "processed"
    assert "Where is my order?\tTrack it online." in detail["extracted_text"]


def test_unreadable_pdf_is_saved_with_failed_processing_status(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("broken.pdf", b"%PDF-1.4\nnot-a-real-pdf", "application/pdf")},
    )
    assert response.status_code == 201
    assert response.json()["processing_status"] == "failed"
    detail = client.get(f"/api/v1/knowledge/documents/{response.json()['id']}").json()
    assert detail["extracted_text"] is None
    assert detail["extraction_error"]


def test_document_detail_returns_not_found_for_unknown_id(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge/documents/not-a-real-id")
    assert response.status_code == 404


def test_rejects_unsupported_file_type(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("malware.exe", b"no", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_rejects_invalid_pdf_signature(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("fake.pdf", b"not a pdf", "application/pdf")},
    )
    assert response.status_code == 415


def test_rejects_empty_file(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert response.status_code == 400
