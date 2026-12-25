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


def test_intelligence_report_extracts_answer_with_source_offsets(client: TestClient) -> None:
    source = "# Returns FAQ\nWhat is your return window?\nYou can return an unused item within 30 days.\n"
    uploaded = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("returns.md", source.encode(), "text/markdown")},
    )
    assert uploaded.status_code == 201

    response = client.get("/api/v1/knowledge/documents/intelligence-report")
    assert response.status_code == 200
    report = response.json()
    assert report["faq_candidate_count"] == 1
    faq = report["faq_candidates"][0]
    assert faq["question"] == "What is your return window?"
    assert "30 days" in faq["answer"]
    assert faq["answer_status"] == "answer_found"
    evidence = faq["sources"][0]
    assert evidence["document_name"] == "returns.md"
    assert source[evidence["question_start_char"]:evidence["question_end_char"]] == faq["question"]
    assert report["covered_topic_count"] >= 1
    assert "returns_and_exchanges" in [item["topic"] for item in report["covered_topics"]]


def test_intelligence_report_flags_question_without_answer(client: TestClient) -> None:
    uploaded = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("faq.txt", b"Can I change my delivery address?", "text/plain")},
    )
    assert uploaded.status_code == 201
    report = client.get("/api/v1/knowledge/documents/intelligence-report").json()
    assert report["faq_missing_answer_count"] == 1
    assert report["faq_candidates"][0]["answer"] == ""
    assert report["faq_candidates"][0]["answer_status"] == "answer_missing"


def test_intelligence_report_reads_csv_question_answer_rows(client: TestClient) -> None:
    uploaded = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("faq.csv", b"question,answer\nWhere is my order?,Track it online.", "text/csv")},
    )
    assert uploaded.status_code == 201
    report = client.get("/api/v1/knowledge/documents/intelligence-report").json()
    assert report["faq_candidate_count"] == 1
    assert report["faq_candidates"][0]["question"] == "Where is my order?"
    assert report["faq_candidates"][0]["answer"] == "Track it online."


def test_intelligence_report_returns_baseline_topic_gaps(client: TestClient) -> None:
    report = client.get("/api/v1/knowledge/documents/intelligence-report").json()
    assert report["document_count"] == 0
    assert report["faq_candidate_count"] == 0
    assert report["uncovered_topic_count"] == report["topic_count"]
    assert report["analysis_mode"] == "deterministic_local_knowledge_intelligence"


def test_intelligence_report_preserves_offsets_for_prefixed_crlf_faq(client: TestClient) -> None:
    source = "# FAQ\r\n  Q: What is the return window?\r\nA: 30 days.\r\n"
    uploaded = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("faq.txt", source.encode(), "text/plain")},
    )
    assert uploaded.status_code == 201
    report = client.get("/api/v1/knowledge/documents/intelligence-report").json()
    faq = report["faq_candidates"][0]
    source_ref = faq["sources"][0]
    assert source[source_ref["question_start_char"]:source_ref["question_end_char"]] == faq["question"]
    assert source[source_ref["answer_start_char"]:source_ref["answer_end_char"]] == faq["answer"]
