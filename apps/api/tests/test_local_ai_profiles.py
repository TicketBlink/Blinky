import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.local_ai import models as local_ai_models  # noqa: F401
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)


@pytest.fixture()
def client(monkeypatch):
    Base.metadata.create_all(bind=engine)

    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    from app.local_ai import router as local_ai_router
    monkeypatch.setattr(local_ai_router, "list_local_models", lambda *args, **kwargs: {
        "available": True,
        "models": [{"name": "simulator:8b"}, {"name": "judge:14b"}],
    })
    monkeypatch.setattr(local_ai_router, "test_local_model", lambda model, provider="ollama", base_url=None: {"success": True, "matched": True, "response": "BLINKY_LOCAL_MODEL_OK"})
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_local_ai_profile_saves_separate_roles(client: TestClient):
    initial = client.get("/api/v1/local-ai/profile")
    assert initial.status_code == 200
    assert initial.json() == {"simulator_model": None, "evaluator_model": None, "provider": "ollama", "openai_compatible_base_url": None}

    saved = client.put("/api/v1/local-ai/profile", json={
        "simulator_model": "simulator:8b",
        "evaluator_model": "judge:14b",
        "provider": "ollama",
    })
    assert saved.status_code == 200
    assert saved.json()["simulator_model"] == "simulator:8b"
    assert saved.json()["evaluator_model"] == "judge:14b"

    reloaded = client.get("/api/v1/local-ai/profile")
    assert reloaded.json() == saved.json()


def test_local_ai_profile_rejects_uninstalled_models(client: TestClient):
    response = client.put("/api/v1/local-ai/profile", json={
        "simulator_model": "not-installed",
        "evaluator_model": "judge:14b",
    })
    assert response.status_code == 422


def test_local_ai_profile_saves_openai_compatible_provider(client: TestClient, monkeypatch):
    from app.local_ai import router as local_ai_router

    monkeypatch.setattr(local_ai_router, "list_local_models", lambda provider, base_url: {
        "available": True, "models": [{"name": "local-model"}],
    })
    monkeypatch.setattr(local_ai_router, "test_local_model", lambda model, provider, base_url: {
        "success": True, "matched": True, "response": "BLINKY_LOCAL_MODEL_OK",
    })
    response = client.put("/api/v1/local-ai/profile", json={
        "simulator_model": "local-model",
        "evaluator_model": "local-model",
        "provider": "openai_compatible",
        "openai_compatible_base_url": "http://localhost:1234/v1",
    })
    assert response.status_code == 200
    assert response.json()["provider"] == "openai_compatible"
    assert response.json()["openai_compatible_base_url"] == "http://localhost:1234/v1"


def test_local_ai_profile_rejects_remote_compatible_endpoint(client: TestClient):
    response = client.put("/api/v1/local-ai/profile", json={
        "simulator_model": "simulator:8b",
        "evaluator_model": "judge:14b",
        "provider": "openai_compatible",
        "openai_compatible_base_url": "https://example.com/v1",
    })
    assert response.status_code == 422
