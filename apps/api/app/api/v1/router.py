from fastapi import APIRouter
from app.knowledge.router import router as knowledge_router

api_router = APIRouter()
api_router.include_router(knowledge_router)
