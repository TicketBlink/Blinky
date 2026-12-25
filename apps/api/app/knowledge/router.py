from pathlib import Path
from typing import Annotated
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.db.session import get_db
from app.knowledge.models import KnowledgeDocument
from app.knowledge.schemas import KnowledgeDocumentRead
from app.knowledge.storage import store_upload

router = APIRouter(prefix="/knowledge/documents", tags=["knowledge"])
DbSession = Annotated[Session, Depends(get_db)]

def get_upload_directory() -> Path:
    return Path(get_settings().uploads_directory).resolve()

@router.get("", response_model=list[KnowledgeDocumentRead])
def list_documents(db: DbSession) -> list[KnowledgeDocument]:
    return list(db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())).all())

@router.post("", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(db: DbSession, file: Annotated[UploadFile, File()], upload_directory: Annotated[Path, Depends(get_upload_directory)]) -> KnowledgeDocument:
    settings = get_settings()
    storage_name, size_bytes, extension = await store_upload(file, upload_directory, settings.max_upload_size_bytes)
    document = KnowledgeDocument(
        original_filename=Path(file.filename or "upload").name[:255],
        storage_filename=storage_name,
        media_type=file.content_type or "application/octet-stream",
        file_extension=extension,
        size_bytes=size_bytes,
        status="uploaded",
    )
    try:
        db.add(document)
        db.commit()
        db.refresh(document)
        return document
    except Exception:
        db.rollback()
        (upload_directory / storage_name).unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="The document could not be saved.") from None
