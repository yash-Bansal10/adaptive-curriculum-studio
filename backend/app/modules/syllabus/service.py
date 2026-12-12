import re

from app.core.exceptions import (
    DomainValidationError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
)
from app.modules.auth.schemas import UserPublicDTO
from app.modules.syllabus.repository import SyllabusRepositoryProtocol
from app.modules.syllabus.schemas import (
    ChunkHitDTO,
    RechunkRequest,
    SyllabusDTO,
    TopicIngestRequest,
)
from app.providers.pdf_parser import ParsedPage, PDFParserProtocol
from app.providers.vector_store import RetrievalStrategy

_CONTEXT_PREFIX_RE = re.compile(r"^\[Course:[^\]]+\]\s*")


class SyllabusService:
    """Coordinates PDF/topic ingestion, chunking, ownership checks, and grounded search."""

    def __init__(
        self,
        parser: PDFParserProtocol,
        repo: SyllabusRepositoryProtocol,
        max_upload_bytes: int,
    ) -> None:
        self._parser = parser
        self._repo = repo
        self._max_upload_bytes = max_upload_bytes

    async def ingest_pdf(
        self,
        user: UserPublicDTO,
        filename: str,
        pdf_bytes: bytes,
        title: str | None = None,
    ) -> SyllabusDTO:
        if not filename.lower().endswith(".pdf"):
            raise DomainValidationError("Only .pdf files are supported for file uploads.")
        if len(pdf_bytes) > self._max_upload_bytes:
            raise PayloadTooLargeError("PDF exceeds maximum 10 MB size limit.")

        pages = self._parser.extract_pages(pdf_bytes)
        resolved_title = (title or filename.rsplit(".", 1)[0]).strip() or "Uploaded Syllabus"
        chunks = self._parser.chunk_text(pages, context_title=resolved_title[:200])
        record = await self._repo.create_syllabus(
            user_id=user.id,
            title=resolved_title[:200],
            source_type="pdf",
            chunks=chunks,
        )
        return SyllabusDTO.model_validate(record)

    async def ingest_topic(
        self,
        user: UserPublicDTO,
        payload: TopicIngestRequest,
    ) -> SyllabusDTO:
        clean_title = payload.title.strip()
        pages = [ParsedPage(page_or_section="Topic Overview", text=payload.topic_text)]
        chunks = self._parser.chunk_text(pages, context_title=clean_title)
        if not chunks:
            raise DomainValidationError("Topic text did not produce indexable content.")
        record = await self._repo.create_syllabus(
            user_id=user.id,
            title=clean_title,
            source_type="topic",
            chunks=chunks,
        )
        return SyllabusDTO.model_validate(record)

    async def get_owned_syllabus(self, user: UserPublicDTO, syllabus_id: str) -> SyllabusDTO:
        record = await self._repo.get_syllabus(syllabus_id)
        if record is None:
            raise NotFoundError("Syllabus not found.")
        if record.user_id != user.id and user.role != "teacher":
            raise ForbiddenError("You do not have access to this syllabus.")
        return SyllabusDTO.model_validate(record)

    async def list_syllabi(self, user: UserPublicDTO) -> list[SyllabusDTO]:
        records = await self._repo.list_by_user(user.id)
        return [SyllabusDTO.model_validate(r) for r in records]

    async def query_grounding(
        self,
        user: UserPublicDTO,
        syllabus_id: str,
        query: str,
        top_k: int = 4,
        strategy: RetrievalStrategy = "contextual_bm25",
    ) -> list[ChunkHitDTO]:
        await self.get_owned_syllabus(user, syllabus_id)
        if not query.strip():
            raise DomainValidationError("Search query must not be empty.")
        hits = await self._repo.search_chunks(
            syllabus_id=syllabus_id, query=query, top_k=top_k, strategy=strategy
        )
        return [
            ChunkHitDTO(
                chunk_id=h.chunk_id,
                syllabus_id=h.syllabus_id,
                page_or_section=h.page_or_section,
                text=h.text,
                score=h.score,
            )
            for h in hits
        ]

    async def list_syllabus_chunks(
        self,
        user: UserPublicDTO,
        syllabus_id: str,
        limit: int = 50,
    ) -> list[ChunkHitDTO]:
        """Return stored contextual chunks in index order for live RAG inspection."""
        await self.get_owned_syllabus(user, syllabus_id)
        chunks = await self._repo.list_chunks(syllabus_id)
        return [
            ChunkHitDTO(
                chunk_id=h.chunk_id,
                syllabus_id=h.syllabus_id,
                page_or_section=h.page_or_section,
                text=h.text,
                score=h.score,
            )
            for h in chunks[: max(limit, 1)]
        ]

    @staticmethod
    def _reconstruct_pages(chunks: list) -> list[ParsedPage]:
        pages: list[ParsedPage] = []
        current_section: str | None = None
        acc = ""
        for chunk in chunks:
            seg = _CONTEXT_PREFIX_RE.sub("", chunk.text).strip()
            if not seg:
                continue
            if chunk.page_or_section != current_section:
                if current_section is not None and acc:
                    pages.append(ParsedPage(page_or_section=current_section, text=acc))
                current_section = chunk.page_or_section
                acc = seg
                continue
            merged = False
            max_overlap = min(len(acc), len(seg), 500)
            for k in range(max_overlap, 14, -1):
                if acc.endswith(seg[:k]):
                    acc += seg[k:]
                    merged = True
                    break
            if not merged:
                acc = f"{acc} {seg}"
        if current_section is not None and acc:
            pages.append(ParsedPage(page_or_section=current_section, text=acc))
        return pages

    async def rechunk_syllabus(
        self,
        user: UserPublicDTO,
        syllabus_id: str,
        payload: RechunkRequest,
    ) -> SyllabusDTO:
        if payload.chunk_size <= payload.overlap:
            raise DomainValidationError("chunk_size must exceed overlap.")
        record = await self.get_owned_syllabus(user, syllabus_id)
        existing = await self._repo.list_chunks(syllabus_id)
        if not existing:
            raise DomainValidationError("No stored chunks found to re-chunk.")
        pages = self._reconstruct_pages(existing)
        new_chunks = self._parser.chunk_text(
            pages,
            chunk_size=payload.chunk_size,
            overlap=payload.overlap,
            context_title=record.title,
        )
        updated = await self._repo.replace_chunks(syllabus_id=syllabus_id, chunks=new_chunks)
        return SyllabusDTO.model_validate(updated)
