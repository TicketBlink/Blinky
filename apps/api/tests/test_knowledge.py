from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.db.session import get_db
from app.knowledge.router import get_upload_directory
from app.main import app
from app.knowledge import models  # noqa: F401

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

def test_upload_and_list_text_document(client: TestClient) -> None:
    content = b"Returns are accepted within 30 days."
    response = client.post("/api/v1/knowledge/documents", files={"file": ("returns.md", content, "text/markdown")})
    assert response.status_code == 201
    assert response.json()["original_filename"] == "returns.md"
    assert response.json()["size_bytes"] == len(content)
    assert len(client.get("/api/v1/knowledge/documents").json()) == 1

def test_rejects_unsupported_file_type(client: TestClient) -> None:
    response = client.post("/api/v1/knowledge/documents", files={"file": ("malware.exe", b"no", "application/octet-stream")})
    assert response.status_code == 415

def test_rejects_invalid_pdf_signature(client: TestClient) -> None:
    response = client.post("/api/v1/knowledge/documents", files={"file": ("fake.pdf", b"not a pdf", "application/pdf")})
    assert response.status_code == 415

def test_rejects_empty_file(client: TestClient) -> None:
    response = client.post("/api/v1/knowledge/documents", files={"file": ("empty.txt", b"", "text/plain")})
    assert response.status_code == 400
