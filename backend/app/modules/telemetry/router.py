import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import StreamingResponse

from app.core.dependencies import get_current_user, get_telemetry_service
from app.modules.auth.schemas import UserPublicDTO
from app.modules.telemetry.schemas import SessionMetricsDTO
from app.modules.telemetry.service import TelemetryService

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])


@router.get("/stream/{session_id}")
async def stream_session_telemetry(
    session_id: str,
    request: Request,
    _current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> StreamingResponse:
    """Stream live SSE agent telemetry events for an active workflow session."""
    queue = service.subscribe(session_id)

    async def event_generator() -> AsyncIterator[str]:
        try:
            # Flush existing historical events first so late subscribers never miss early steps
            existing = await service.get_session_metrics(session_id)
            for past_event in existing.events:
                yield f"data: {past_event.model_dump_json()}\n\n"

            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {event.model_dump_json()}\n\n"
                except TimeoutError:
                    yield ": heartbeat\n\n"
        finally:
            service.unsubscribe(session_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get(
    "/metrics/{session_id}",
    response_model=SessionMetricsDTO,
    status_code=status.HTTP_200_OK,
)
async def get_session_metrics(
    session_id: str,
    _current_user: Annotated[UserPublicDTO, Depends(get_current_user)],
    service: Annotated[TelemetryService, Depends(get_telemetry_service)],
) -> SessionMetricsDTO:
    """Return aggregated telemetry metrics and event history for a session."""
    return await service.get_session_metrics(session_id)
