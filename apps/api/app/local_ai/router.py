from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.local_ai.client import OllamaHTTPError, OllamaModelLoadError, delete_local_model, diagnose_local_runtime, get_device_diagnostics, get_model_recommendations, list_local_models, test_local_model, validate_openai_compatible_base_url
from app.local_ai.downloads import cancel_model_download, get_model_download, preflight_model_download, start_model_download
from app.local_ai.models import LocalAIProfile

router = APIRouter(prefix="/local-ai", tags=["local AI"])
DbSession = Annotated[Session, Depends(get_db)]


class ModelDeleteRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    confirm_delete: bool


class ModelTestRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    provider: Literal["ollama", "openai_compatible"] = "ollama"
    base_url: str | None = Field(default=None, max_length=500)


class ModelDownloadRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)


class ModelDownloadStartRequest(ModelDownloadRequest):
    confirm_download: bool
    acknowledge_disk_warning: bool = False


class ModelProfileUpdate(BaseModel):
    simulator_model: str = Field(min_length=1, max_length=200)
    evaluator_model: str = Field(min_length=1, max_length=200)
    provider: Literal["ollama", "openai_compatible"] = "ollama"
    openai_compatible_base_url: str | None = Field(default=None, max_length=500)


def _profile_payload(profile: LocalAIProfile | None) -> dict:
    return {
        "simulator_model": profile.simulator_model if profile else None,
        "evaluator_model": profile.evaluator_model if profile else None,
        "provider": (profile.provider or "ollama") if profile else "ollama",
        "openai_compatible_base_url": profile.openai_compatible_base_url if profile else None,
    }


@router.get("/recommendations")
def get_local_model_recommendations() -> dict:
    """Recommend local simulator/evaluator models and estimate available disk space."""
    return get_model_recommendations()


@router.post("/downloads/preflight")
def check_model_download(payload: ModelDownloadRequest) -> dict:
    """Check approximate disk capacity without starting a download."""
    try:
        return preflight_model_download(payload.model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None


@router.post("/downloads")
def begin_model_download(payload: ModelDownloadStartRequest) -> dict:
    """Start one explicitly confirmed download from the curated model catalogue."""
    try:
        return start_model_download(payload.model, payload.confirm_download, payload.acknowledge_disk_warning)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None


@router.get("/downloads/{job_id}")
def read_model_download(job_id: str) -> dict:
    try:
        return get_model_download(job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Download job was not found or has expired.") from None


@router.post("/downloads/{job_id}/cancel")
def stop_model_download(job_id: str) -> dict:
    try:
        return cancel_model_download(job_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Download job was not found or has expired.") from None


@router.get("/device")
def get_device_info() -> dict:
    """Report coarse hardware facts for conservative local model guidance."""
    return get_device_diagnostics()


@router.get("/diagnostics")
def get_local_runtime_diagnostics() -> dict:
    """Distinguish a missing Ollama command from a stopped or reachable server."""
    return diagnose_local_runtime()


@router.get("/models")
def get_local_models(provider: Literal["ollama", "openai_compatible"] = "ollama", base_url: str | None = None) -> dict:
    """List already-installed models from a local Ollama or OpenAI-compatible runtime."""
    try:
        return list_local_models(provider, base_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.delete("/models")
def remove_local_model(payload: ModelDeleteRequest, db: DbSession) -> dict:
    """Remove an installed model only after explicit confirmation and role checks."""
    if payload.confirm_delete is not True:
        raise HTTPException(status_code=422, detail="Explicit model-removal confirmation is required.")
    profile = db.get(LocalAIProfile, 1)
    if profile and payload.model in {profile.simulator_model, profile.evaluator_model}:
        raise HTTPException(status_code=409, detail="This model is assigned to a simulator or evaluator role. Assign another installed model to both roles before removing it.")
    try:
        return delete_local_model(payload.model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except OllamaHTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Ollama rejected model removal (HTTP {exc.status_code}).") from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="Blinky could not safely verify model removal. Refresh the installed model list before trying again.") from None


@router.post("/test")
def run_model_smoke_test(payload: ModelTestRequest) -> dict:
    """Run one fixed prompt against an already-installed local model."""
    try:
        return test_local_model(payload.model, payload.provider, payload.base_url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except OllamaModelLoadError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The selected local AI server could not complete the model test. Check its address and that its API server is running.") from None


@router.get("/profile")
def get_local_ai_profile(db: DbSession) -> dict:
    """Return the locally selected simulator and evaluator models."""
    return _profile_payload(db.get(LocalAIProfile, 1))


@router.put("/profile")
def update_local_ai_profile(payload: ModelProfileUpdate, db: DbSession) -> dict:
    """Persist role selections only when both models are installed locally."""
    if payload.provider == "openai_compatible":
        if not payload.openai_compatible_base_url:
            raise HTTPException(status_code=422, detail="Enter the local compatible server address.")
        try:
            validate_openai_compatible_base_url(payload.openai_compatible_base_url)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
    inventory = list_local_models(payload.provider, payload.openai_compatible_base_url)
    if not inventory["available"]:
        raise HTTPException(status_code=503, detail="The selected local AI runtime is unavailable.")
    installed = {item["name"] for item in inventory["models"]}
    missing = [name for name in (payload.simulator_model, payload.evaluator_model) if name not in installed]
    if missing:
        raise HTTPException(status_code=422, detail="Both selected models must be installed in the configured local runtime.")

    # Load-test each distinct selected model before persisting a role assignment.
    for model_name in dict.fromkeys((payload.simulator_model, payload.evaluator_model)):
        try:
            test_result = test_local_model(model_name, payload.provider, payload.openai_compatible_base_url)
        except (OllamaModelLoadError, RuntimeError):
            raise HTTPException(status_code=503, detail=f"Blinky could not verify the required response from {model_name}. Check the model/runtime and try again.") from None
        if not test_result.get("success") or test_result.get("matched") is not True or not isinstance(test_result.get("response"), str) or not test_result["response"].strip():
            raise HTTPException(status_code=422, detail=f"The local smoke test did not receive the exact expected response from {model_name}.")

    profile = db.get(LocalAIProfile, 1)
    if profile is None:
        profile = LocalAIProfile(id=1)
        db.add(profile)
    profile.simulator_model = payload.simulator_model
    profile.evaluator_model = payload.evaluator_model
    profile.provider = payload.provider
    profile.openai_compatible_base_url = payload.openai_compatible_base_url if payload.provider == "openai_compatible" else None
    db.commit()
    db.refresh(profile)
    return _profile_payload(profile)
