from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db
from app.knowledge.chunking import split_text
from app.knowledge.extraction import ExtractionError, extract_text
from app.knowledge.models import KnowledgeChunk, KnowledgeDocument
from app.knowledge.intelligence import analyze_knowledge_intelligence
from app.knowledge.quality import analyze_knowledge_quality
from app.knowledge.schemas import KnowledgeChunkRead, KnowledgeDocumentDetail, KnowledgeDocumentRead
from app.knowledge.storage import safe_original_filename, store_upload

router = APIRouter(prefix="/knowledge/documents", tags=["knowledge"])
DbSession = Annotated[Session, Depends(get_db)]


def get_upload_directory() -> Path:
    return Path(get_settings().uploads_directory).expanduser()


@router.get("", response_model=list[KnowledgeDocumentRead])
def list_documents(db: DbSession) -> list[KnowledgeDocument]:
    statement = select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc())
    return list(db.scalars(statement).all())


@router.get("/{document_id}/chunks", response_model=list[KnowledgeChunkRead])
def list_document_chunks(document_id: str, db: DbSession) -> list[KnowledgeChunk]:
    if db.get(KnowledgeDocument, document_id) is None:
        raise HTTPException(status_code=404, detail="Knowledge document not found.")
    statement = (
        select(KnowledgeChunk)
        .where(KnowledgeChunk.document_id == document_id)
        .order_by(KnowledgeChunk.chunk_index.asc())
    )
    return list(db.scalars(statement).all())



@router.get("/quality-report")
def read_knowledge_quality_report(db: DbSession) -> dict:
    max_documents = 100
    max_chunks = 5_000
    documents = list(db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.created_at.asc()).limit(max_documents)).all())
    chunks = list(db.scalars(select(KnowledgeChunk).order_by(KnowledgeChunk.document_id, KnowledgeChunk.chunk_index).limit(max_chunks)).all())
    report = analyze_knowledge_quality(documents, chunks)
    report["analysis_limited"] = len(documents) == max_documents or len(chunks) == max_chunks
    return report


@router.get("/intelligence-report")
def read_knowledge_intelligence_report(db: DbSession) -> dict:
    max_documents = 100
    max_chunks = 5_000
    documents = list(
        db.scalars(
            select(KnowledgeDocument)
            .order_by(KnowledgeDocument.created_at.asc())
            .limit(max_documents)
        ).all()
    )
    document_ids = [document.id for document in documents]
    chunks = []
    if document_ids:
        chunks = list(
            db.scalars(
                select(KnowledgeChunk)
                .where(KnowledgeChunk.document_id.in_(document_ids))
                .order_by(KnowledgeChunk.document_id, KnowledgeChunk.chunk_index)
                .limit(max_chunks)
            ).all()
        )
    report = analyze_knowledge_intelligence(documents, chunks)
    report["analysis_limited"] = (
        len(documents) == max_documents or len(chunks) == max_chunks
    )
    return report


@router.get("/{document_id}", response_model=KnowledgeDocumentDetail)
def read_document(document_id: str, db: DbSession) -> KnowledgeDocument:
    document = db.get(KnowledgeDocument, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Knowledge document not found.")
    return document


@router.post("", response_model=KnowledgeDocumentRead, status_code=status.HTTP_201_CREATED)
async def upload_document(
    db: DbSession,
    file: Annotated[UploadFile, File()],
    upload_directory: Annotated[Path, Depends(get_upload_directory)],
) -> KnowledgeDocument:
    settings = get_settings()
    storage_name, size_bytes, extension = await store_upload(
        file, upload_directory, settings.max_upload_size_bytes
    )
    document = KnowledgeDocument(
        original_filename=safe_original_filename(file.filename)[:255],
        storage_filename=storage_name,
        media_type=file.content_type or "application/octet-stream",
        file_extension=extension,
        size_bytes=size_bytes,
        status="uploaded",
        processing_status="pending",
    )
    try:
        document.extracted_text = extract_text(upload_directory / storage_name, extension)
        document.extracted_characters = len(document.extracted_text)
        document.processing_status = "processed"
    except ExtractionError as error:
        document.processing_status = "failed"
        document.extraction_error = str(error)[:255]

    try:
        db.add(document)
        db.flush()
        if document.extracted_text:
            chunks = [
                KnowledgeChunk(document_id=document.id, **chunk)
                for chunk in split_text(document.extracted_text)
            ]
            db.add_all(chunks)
        db.commit()
        db.refresh(document)
        return document
    except Exception:
        db.rollback()
        (upload_directory / storage_name).unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="The document could not be saved.") from None
