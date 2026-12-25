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
    created_at: datetime
