from pathlib import Path
import zipfile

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


def test_upload_creates_source_linked_chunks(client: TestClient) -> None:
    source = "A" * 3_000
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("long-guide.txt", source.encode(), "text/plain")},
    )
    assert response.status_code == 201
    document_id = response.json()["id"]

    chunks_response = client.get(f"/api/v1/knowledge/documents/{document_id}/chunks")
    assert chunks_response.status_code == 200
    chunks = chunks_response.json()
    assert len(chunks) == 3
    assert [chunk["chunk_index"] for chunk in chunks] == [0, 1, 2]
    for chunk in chunks:
        start = chunk["start_char"]
        end = chunk["end_char"]
        assert chunk["content"] == source[start:end]
        assert len(chunk["content"]) <= 1_200
        assert len(chunk["content_hash"]) == 64


def test_chunks_endpoint_returns_not_found_for_unknown_document(client: TestClient) -> None:
    response = client.get("/api/v1/knowledge/documents/missing/chunks")
    assert response.status_code == 404


def test_failed_extraction_creates_no_chunks(client: TestClient) -> None:
    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("blank.txt", b"   ", "text/plain")},
    )
    assert response.status_code == 201
    document_id = response.json()["id"]
    chunks = client.get(f"/api/v1/knowledge/documents/{document_id}/chunks")
    assert chunks.status_code == 200
    assert chunks.json() == []


def test_quality_report_endpoint_returns_local_analysis(client: TestClient) -> None:
    uploaded = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("short.txt", b"tiny", "text/plain")},
    )
    assert uploaded.status_code == 201

    response = client.get("/api/v1/knowledge/documents/quality-report")
    assert response.status_code == 200
    report = response.json()
    assert report["document_count"] == 1
    assert report["analysis_mode"] == "deterministic_local_checks"
    assert any(item["type"] == "thin_content" for item in report["findings"])



def test_pdf_extraction_stops_when_text_limit_is_exceeded(tmp_path: Path, monkeypatch) -> None:
    from app.knowledge import extraction

    class Page:
        def __init__(self, value: str, should_be_read: bool = True):
            self.value = value
            self.should_be_read = should_be_read

        def extract_text(self) -> str:
            if not self.should_be_read:
                raise AssertionError("PDF extraction continued after exceeding its text limit.")
            return self.value

    class Pages:
        def __iter__(self):
            yield Page("A" * extraction.MAX_CHARS)
            yield Page("must not be extracted", should_be_read=False)

    class Reader:
        is_encrypted = False
        pages = Pages()

        def __init__(self, *_args, **_kwargs):
            pass

    monkeypatch.setattr(extraction, "PdfReader", Reader)
    pdf_path = tmp_path / "oversized-text.pdf"
    pdf_path.write_bytes(b"%PDF-1.4")

    with pytest.raises(extraction.ExtractionError, match="1,000,000 character limit"):
        extraction.extract_text(pdf_path, ".pdf")



def test_docx_extraction_stops_when_text_limit_is_exceeded(tmp_path: Path, monkeypatch) -> None:
    from app.knowledge import extraction

    class Paragraph:
        def __init__(self, value: str):
            self.text = value

    class Paragraphs:
        def __iter__(self):
            yield Paragraph("A" * extraction.MAX_CHARS)
            raise AssertionError("DOCX extraction continued after exceeding its text limit.")

    class FakeDocument:
        paragraphs = Paragraphs()
        tables = []

    monkeypatch.setattr(extraction, "Document", lambda _path: FakeDocument())
    docx_path = tmp_path / "oversized-text.docx"
    docx_path.write_bytes(b"test")

    with pytest.raises(extraction.ExtractionError, match="1,000,000 character limit"):
        extraction.extract_text(docx_path, ".docx")


def test_csv_extraction_stops_when_text_limit_is_exceeded(tmp_path: Path) -> None:
    from app.knowledge import extraction

    csv_path = tmp_path / "oversized.csv"
    csv_path.write_text(("A" * 100_000 + "\n") * 11, encoding="utf-8")

    with pytest.raises(extraction.ExtractionError, match="1,000,000 character limit"):
        extraction.extract_text(csv_path, ".csv")



def test_upload_rejects_symlink_storage_directory(client: TestClient, tmp_path: Path) -> None:
    real_directory = tmp_path / "real-uploads"
    real_directory.mkdir()
    symlink_directory = tmp_path / "uploads-link"
    symlink_directory.symlink_to(real_directory, target_is_directory=True)
    app.dependency_overrides[get_upload_directory] = lambda: symlink_directory

    response = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("safe.txt", b"private knowledge", "text/plain")},
    )

    assert response.status_code == 409
    assert "symbolic link" in response.json()["detail"]
    assert list(real_directory.iterdir()) == []



def _write_docx_archive(path: Path, extra_entries=()) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
        for entry in extra_entries:
            if isinstance(entry, tuple):
                info, value = entry
                archive.writestr(info, value)
            else:
                archive.writestr(entry, "unexpected")


@pytest.mark.parametrize(
    "unsafe_name",
    ["../outside.txt", "/absolute.txt", "word\\\\escape.txt", "word//nested.txt", "word/./nested.txt"],
)
def test_docx_upload_rejects_unsafe_archive_paths(tmp_path: Path, unsafe_name: str) -> None:
    from fastapi import HTTPException
    from app.knowledge.storage import validate_file_content

    path = tmp_path / "unsafe.docx"
    _write_docx_archive(path, [unsafe_name])

    with pytest.raises(HTTPException) as error:
        validate_file_content(path, ".docx")
    assert error.value.status_code == 415


def test_docx_upload_rejects_duplicate_archive_members(tmp_path: Path) -> None:
    from fastapi import HTTPException
    from app.knowledge.storage import validate_file_content

    path = tmp_path / "duplicate.docx"
    _write_docx_archive(path, ["word/document.xml"])

    with pytest.raises(HTTPException) as error:
        validate_file_content(path, ".docx")
    assert error.value.status_code == 415


def test_docx_upload_rejects_symbolic_link_archive_members(tmp_path: Path) -> None:
    from fastapi import HTTPException
    from app.knowledge.storage import validate_file_content

    path = tmp_path / "symlink.docx"
    link = zipfile.ZipInfo("word/link")
    link.create_system = 3
    link.external_attr = (0o120777 << 16) | 0o777
    _write_docx_archive(path, [(link, "outside-target")])

    with pytest.raises(HTTPException) as error:
        validate_file_content(path, ".docx")
    assert error.value.status_code == 415
