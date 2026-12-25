from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.knowledge import models as knowledge_models  # noqa: F401
from app.scenarios import models as scenario_models  # noqa: F401
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client():
    Base.metadata.create_all(bind=engine)
    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_manual_scenario_lifecycle_and_safe_run_record(client: TestClient):
    created = client.post("/api/v1/scenarios", json={
        "title": "Late delivery question",
        "customer_goal": "Find the current order status",
        "opening_message": "My order is late. Can you help?",
        "expected_behavior": "Ask for an order reference and avoid inventing a delivery date.",
    })
    assert created.status_code == 201
    scenario_id = created.json()["id"]
    blocked = client.post("/api/v1/simulation-runs", json={"scenario_id": scenario_id})
    assert blocked.status_code == 409
    ready = client.patch(f"/api/v1/scenarios/{scenario_id}", json={"status": "ready"})
    assert ready.status_code == 200
    run = client.post("/api/v1/simulation-runs", json={"scenario_id": scenario_id})
    assert run.status_code == 201
    assert run.json()["status"] == "not_started"
    assert run.json()["execution_mode"] == "not_configured"
    assert run.json()["transcript_json"] == "[]"
    assert client.delete(f"/api/v1/scenarios/{scenario_id}").status_code == 409


def test_missing_scenario_returns_404_for_run(client: TestClient):
    response = client.post("/api/v1/simulation-runs", json={"scenario_id": "missing"})
    assert response.status_code == 404


def test_knowledge_faq_creates_source_linked_draft_scenarios_idempotently(client: TestClient):
    upload = client.post(
        "/api/v1/knowledge/documents",
        files={"file": ("faq.txt", b"Where is my order?\\nTrack it online using your order number.", "text/plain")},
    )
    assert upload.status_code == 201
    generated = client.post("/api/v1/scenarios/from-knowledge")
    assert generated.status_code == 201
    scenarios = generated.json()
    assert len(scenarios) == 1
    assert scenarios[0]["origin"] == "knowledge"
    assert scenarios[0]["status"] == "draft"
    assert scenarios[0]["source_document_id"] == upload.json()["id"]
    assert scenarios[0]["source_chunk_id"]
    assert "Track it online" in scenarios[0]["expected_behavior"]
    repeated = client.post("/api/v1/scenarios/from-knowledge")
    assert repeated.status_code == 201
    assert repeated.json() == []
