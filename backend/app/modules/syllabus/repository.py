from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.orm import SyllabusChunkModel, SyllabusModel
from app.providers.pdf_parser import TextChunk
from app.providers.vector_store import ChunkHit, RetrievalStrategy, VectorStoreProtocol


@dataclass(slots=True)
class SyllabusRecord:
    """Domain representation of a persisted syllabus."""

    id: str
    user_id: str
    title: str
    source_type: str
    chunk_count: int
    created_at: datetime


class SyllabusRepositoryProtocol(Protocol):
    """Repository contract exposed to SyllabusService and downstream agent modules."""

    async def create_syllabus(
        self,
        user_id: str,
        title: str,
        source_type: str,
        chunks: list[TextChunk],
    ) -> SyllabusRecord: ...

    async def get_syllabus(self, syllabus_id: str) -> SyllabusRecord | None: ...

    async def list_by_user(self, user_id: str) -> list[SyllabusRecord]: ...

    async def search_chunks(
        self,
        syllabus_id: str,
        query: str,
        top_k: int = 4,
        strategy: RetrievalStrategy = "contextual_bm25",
    ) -> list[ChunkHit]: ...

    async def list_chunks(self, syllabus_id: str) -> list[ChunkHit]: ...

    async def replace_chunks(
        self, syllabus_id: str, chunks: list[TextChunk]
    ) -> SyllabusRecord: ...


class SQLiteLocalRAGSyllabusRepository:
    """Persists syllabus metadata & chunks in SQLite and indexes them in local RAG."""

    def __init__(self, session: AsyncSession, vector_store: VectorStoreProtocol) -> None:
        self._session = session
        self._vector_store = vector_store

    @staticmethod
    def _to_record(model: SyllabusModel) -> SyllabusRecord:
        return SyllabusRecord(
            id=model.id,
            user_id=model.user_id,
            title=model.title,
            source_type=model.source_type,
            chunk_count=model.chunk_count,
            created_at=model.created_at,
        )

    async def create_syllabus(
        self,
        user_id: str,
        title: str,
        source_type: str,
        chunks: list[TextChunk],
    ) -> SyllabusRecord:
        syllabus = SyllabusModel(
            user_id=user_id,
            title=title,
            source_type=source_type,
            chunk_count=len(chunks),
        )
        self._session.add(syllabus)
        await self._session.flush()

        for chunk in chunks:
            self._session.add(
                SyllabusChunkModel(
                    syllabus_id=syllabus.id,
                    chunk_index=chunk.chunk_index,
                    page_or_section=chunk.page_or_section,
                    text=chunk.text,
                )
            )
        await self._session.commit()
        await self._session.refresh(syllabus)

        self._vector_store.index_chunks(syllabus_id=syllabus.id, chunks=chunks)
        return self._to_record(syllabus)

    async def get_syllabus(self, syllabus_id: str) -> SyllabusRecord | None:
        stmt = select(SyllabusModel).where(SyllabusModel.id == syllabus_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_record(model) if model else None

    async def list_by_user(self, user_id: str) -> list[SyllabusRecord]:
        stmt = (
            select(SyllabusModel)
            .where(SyllabusModel.user_id == user_id)
            .order_by(SyllabusModel.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return [self._to_record(m) for m in result.scalars().all()]

    async def search_chunks(
        self,
        syllabus_id: str,
        query: str,
        top_k: int = 4,
        strategy: RetrievalStrategy = "contextual_bm25",
    ) -> list[ChunkHit]:
        return self._vector_store.search(
            syllabus_id=syllabus_id, query=query, top_k=top_k, strategy=strategy
        )

    async def list_chunks(self, syllabus_id: str) -> list[ChunkHit]:
        stmt = (
            select(SyllabusChunkModel)
            .where(SyllabusChunkModel.syllabus_id == syllabus_id)
            .order_by(SyllabusChunkModel.chunk_index.asc())
        )
        result = await self._session.execute(stmt)
        return [
            ChunkHit(
                chunk_id=f"{syllabus_id}:{row.chunk_index}",
                syllabus_id=syllabus_id,
                page_or_section=row.page_or_section,
                text=row.text,
                score=1.0,
            )
            for row in result.scalars().all()
        ]

    async def replace_chunks(
        self, syllabus_id: str, chunks: list[TextChunk]
    ) -> SyllabusRecord:
        await self._session.execute(
            delete(SyllabusChunkModel).where(SyllabusChunkModel.syllabus_id == syllabus_id)
        )
        stmt = select(SyllabusModel).where(SyllabusModel.id == syllabus_id)
        syllabus = (await self._session.execute(stmt)).scalar_one()
        syllabus.chunk_count = len(chunks)

        for chunk in chunks:
            self._session.add(
                SyllabusChunkModel(
                    syllabus_id=syllabus.id,
                    chunk_index=chunk.chunk_index,
                    page_or_section=chunk.page_or_section,
                    text=chunk.text,
                )
            )
        await self._session.commit()
        await self._session.refresh(syllabus)

        self._vector_store.delete_syllabus_chunks(syllabus_id)
        self._vector_store.index_chunks(syllabus_id=syllabus_id, chunks=chunks)
        return self._to_record(syllabus)
