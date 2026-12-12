from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TopicIngestRequest(BaseModel):
    """JSON payload for ingesting a course syllabus from plain topic text."""

    title: str = Field(min_length=2, max_length=200)
    topic_text: str = Field(min_length=10, max_length=50000)


class RechunkRequest(BaseModel):
    """Parameters to re-chunk and re-index an existing syllabus with contextual headers."""

    chunk_size: int = Field(default=600, ge=200, le=2000)
    overlap: int = Field(default=100, ge=0, le=500)


class SyllabusDTO(BaseModel):
    """Public syllabus summary returned after ingestion or listing."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    title: str
    source_type: Literal["pdf", "topic"]
    chunk_count: int
    created_at: datetime


class ChunkHitDTO(BaseModel):
    """Grounded syllabus chunk returned by local RAG search."""

    chunk_id: str
    syllabus_id: str
    page_or_section: str
    text: str
    score: float
