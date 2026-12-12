from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, UploadFile, status
from pydantic import ValidationError

from app.core.dependencies import get_current_user, get_syllabus_service
from app.core.exceptions import DomainValidationError
from app.modules.auth.schemas import UserPublicDTO
from app.modules.syllabus.schemas import (
    ChunkHitDTO,
    RechunkRequest,
    SyllabusDTO,
    TopicIngestRequest,
)
from app.modules.syllabus.service import SyllabusService
from app.providers.vector_store import RetrievalStrategy

router = APIRouter(prefix="/api/syllabus", tags=["syllabus"])


@router.post("/ingest", response_model=SyllabusDTO, status_code=status.HTTP_201_CREATED)
async def ingest_syllabus(
    request: Request,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[SyllabusService, Depends(get_syllabus_service)],
) -> SyllabusDTO:
    """Ingest either a JSON topic payload or a multipart PDF upload."""
    content_type = (request.headers.get("content-type") or "").lower()

    if "application/json" in content_type:
        raw_body = await request.json()
        try:
            payload = TopicIngestRequest.model_validate(raw_body)
        except ValidationError as exc:
            raise DomainValidationError(
                "Invalid topic ingestion payload.", details=exc.errors()
            ) from exc
        return await service.ingest_topic(user=current_user, payload=payload)

    if "multipart/form-data" in content_type:
        form = await request.form()
        upload = form.get("file")
        title_val = form.get("title")
        topic_val = form.get("topic_text")
        title_str = str(title_val) if isinstance(title_val, str) and title_val.strip() else None

        if isinstance(upload, UploadFile) or (
            upload is not None and hasattr(upload, "read") and hasattr(upload, "filename")
        ):
            pdf_bytes = await upload.read()
            filename = getattr(upload, "filename", None) or "syllabus.pdf"
            return await service.ingest_pdf(
                user=current_user,
                filename=filename,
                pdf_bytes=pdf_bytes,
                title=title_str,
            )

        if isinstance(topic_val, str) and topic_val.strip():
            payload = TopicIngestRequest(
                title=title_str or "Course Topic",
                topic_text=topic_val,
            )
            return await service.ingest_topic(user=current_user, payload=payload)

    raise DomainValidationError(
        "Provide either JSON {title, topic_text} or multipart form-data with a PDF file."
    )


@router.get("", response_model=list[SyllabusDTO], status_code=status.HTTP_200_OK)
async def list_user_syllabi(
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[SyllabusService, Depends(get_syllabus_service)],
) -> list[SyllabusDTO]:
    """List syllabi owned by the authenticated user."""
    return await service.list_syllabi(user=current_user)


@router.get(
    "/{syllabus_id}/chunks/all",
    response_model=list[ChunkHitDTO],
    status_code=status.HTTP_200_OK,
)
async def list_all_syllabus_chunks(
    syllabus_id: str,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[SyllabusService, Depends(get_syllabus_service)],
    limit: int = Query(default=50, ge=1, le=200),
) -> list[ChunkHitDTO]:
    """List stored syllabus chunks in order to inspect contextual headers."""
    return await service.list_syllabus_chunks(
        user=current_user,
        syllabus_id=syllabus_id,
        limit=limit,
    )


@router.get(
    "/{syllabus_id}/chunks",
    response_model=list[ChunkHitDTO],
    status_code=status.HTTP_200_OK,
)
async def search_syllabus_chunks(
    syllabus_id: str,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[SyllabusService, Depends(get_syllabus_service)],
    q: str = Query(min_length=1),
    top_k: int = Query(default=4, ge=1, le=20),
    strategy: Annotated[RetrievalStrategy, Query()] = "contextual_bm25",
) -> list[ChunkHitDTO]:
    """Query top-k locally retrieved syllabus chunks using the selected retrieval strategy."""
    return await service.query_grounding(
        user=current_user,
        syllabus_id=syllabus_id,
        query=q,
        top_k=top_k,
        strategy=strategy,
    )


@router.post(
    "/{syllabus_id}/rechunk",
    response_model=SyllabusDTO,
    status_code=status.HTTP_200_OK,
)
async def rechunk_syllabus(
    syllabus_id: str,
    payload: RechunkRequest,
    current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[SyllabusService, Depends(get_syllabus_service)],
) -> SyllabusDTO:
    """Re-chunk and re-index an existing syllabus with contextual headers."""
    return await service.rechunk_syllabus(
        user=current_user,
        syllabus_id=syllabus_id,
        payload=payload,
    )
