import asyncio
import json
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from app.modules.learners.repository import TelemetryMetricRepositoryProtocol
from app.modules.telemetry.schemas import SessionMetricsDTO, TelemetryEventDTO


class TelemetryBus:
    """In-memory pub/sub hub mapping session_id to live SSE subscriber queues."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[TelemetryEventDTO]]] = defaultdict(set)

    def subscribe(self, session_id: str) -> asyncio.Queue[TelemetryEventDTO]:
        queue: asyncio.Queue[TelemetryEventDTO] = asyncio.Queue()
        self._subscribers[session_id].add(queue)
        return queue

    def unsubscribe(self, session_id: str, queue: asyncio.Queue[TelemetryEventDTO]) -> None:
        queues = self._subscribers.get(session_id)
        if queues is None:
            return
        queues.discard(queue)
        if not queues:
            self._subscribers.pop(session_id, None)

    def publish(self, event: TelemetryEventDTO) -> None:
        for queue in list(self._subscribers.get(event.session_id, ())):
            queue.put_nowait(event)


class TelemetryService:
    """Coordinates live SSE telemetry emission and SQLite metric persistence."""

    def __init__(
        self,
        metric_repo: TelemetryMetricRepositoryProtocol,
        bus: TelemetryBus | None = None,
    ) -> None:
        self._repo = metric_repo
        self._bus = bus or TelemetryBus()

    def subscribe(self, session_id: str) -> asyncio.Queue[TelemetryEventDTO]:
        return self._bus.subscribe(session_id)

    def unsubscribe(self, session_id: str, queue: asyncio.Queue[TelemetryEventDTO]) -> None:
        self._bus.unsubscribe(session_id, queue)

    async def emit(
        self,
        session_id: str,
        agent_name: str,
        event_type: str,
        provider: str = "",
        cached: bool = False,
        latency_ms: int = 0,
        details: dict[str, Any] | None = None,
    ) -> TelemetryEventDTO:
        details_payload = details or {}
        dto = TelemetryEventDTO(
            session_id=session_id,
            agent_name=agent_name,
            event_type=event_type,
            provider=provider,
            cached=cached,
            latency_ms=latency_ms,
            details=details_payload,
            timestamp=datetime.now(UTC),
        )
        self._bus.publish(dto)
        await self._repo.record_metric(
            session_id=session_id,
            agent_name=agent_name,
            event_type=event_type,
            provider=provider,
            cached=cached,
            latency_ms=latency_ms,
            details_json=json.dumps(details_payload),
        )
        return dto

    async def get_session_metrics(self, session_id: str) -> SessionMetricsDTO:
        rows = await self._repo.get_session_metrics(session_id)
        events = [
            TelemetryEventDTO(
                session_id=r.session_id,
                agent_name=r.agent_name,
                event_type=r.event_type,
                provider=r.provider,
                cached=r.cached,
                latency_ms=r.latency_ms,
                details=json.loads(r.details_json or "{}"),
                timestamp=r.created_at,
            )
            for r in rows
        ]

        completed = [e for e in events if e.event_type == "completed"]
        critic_rejections = sum(1 for e in events if e.event_type == "critic_rejected")
        cache_hits = sum(1 for e in completed if e.cached)
        avg_latency = (
            round(sum(e.latency_ms for e in completed) / len(completed), 2)
            if completed
            else 0.0
        )
        provider_counts: dict[str, int] = defaultdict(int)
        for e in completed:
            if e.provider:
                provider_counts[e.provider] += 1

        return SessionMetricsDTO(
            session_id=session_id,
            total_calls=len(completed),
            critic_rejections=critic_rejections,
            cache_hits=cache_hits,
            avg_latency_ms=avg_latency,
            provider_counts=dict(provider_counts),
            events=events,
        )
