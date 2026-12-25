from fastapi import APIRouter

from app.local_ai.client import list_local_models

router = APIRouter(prefix="/local-ai", tags=["local AI"])


@router.get("/models")
def get_local_models() -> dict:
    """Report local Ollama availability and list installed models; never downloads or runs one."""
    return list_local_models()
