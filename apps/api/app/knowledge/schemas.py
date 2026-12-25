from datetime import datetime

from pydantic import BaseModel, ConfigDict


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
