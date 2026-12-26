from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class DocumentMetadata(BaseModel):
    id: int
    title: str
    uploaded_user: UUID | None
    created_at: datetime
    filename: str


class UploadResult(DocumentMetadata):
    status: str


class FileList(BaseModel):
    files: list[str]
    total_files: int
    documents: list[DocumentMetadata]


class SearchHit(BaseModel):
    id: str | int
    score: float
    payload: dict | None
    rerank_score: float | None = None
    
