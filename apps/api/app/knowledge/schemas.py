from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    original_filename: str
    media_type: str
    file_extension: str
    size_bytes: int
    status: str
    processing_status: str
    extracted_characters: int
    created_at: datetime


class KnowledgeDocumentDetail(KnowledgeDocumentRead):
    extracted_text: str | None
    extraction_error: str | None


class KnowledgeChunkRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    document_id: str
    chunk_index: int
    start_char: int
    end_char: int
    content: str
    content_hash: str = Field(description="SHA-256 of the exact chunk text.")
    created_at: datetime
