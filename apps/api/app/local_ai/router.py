from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.local_ai.client import list_local_models, test_local_model

router = APIRouter(prefix="/local-ai", tags=["local AI"])


class ModelTestRequest(BaseModel):
    model: str = Field(min_length=1, max_length=200)


@router.get("/models")
def get_local_models() -> dict:
    """Report local Ollama availability and list installed models; never downloads one."""
    return list_local_models()


@router.post("/test")
def run_model_smoke_test(payload: ModelTestRequest) -> dict:
    """Run one fixed prompt against an already-installed local model."""
    try:
        return test_local_model(payload.model)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    except RuntimeError:
        raise HTTPException(status_code=503, detail="The local model test could not be completed.") from None
