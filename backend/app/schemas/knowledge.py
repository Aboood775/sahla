import uuid
from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, Field, StringConstraints

from app.models import DocumentStatus
from app.schemas.common import ORMModel


class PastedText(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200_000)]


class DocumentOut(ORMModel):
    id: uuid.UUID
    filename: str
    status: DocumentStatus
    error: str | None
    created_at: datetime
    chunk_count: int = 0


class SearchRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    k: int = Field(default=5, ge=1, le=20)


class SearchHitOut(BaseModel):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str | None
    content: str
    score: float
    vector_rank: int | None
    keyword_rank: int | None
    metadata: dict[str, Any]
