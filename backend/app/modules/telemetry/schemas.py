from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TelemetryEventDTO(BaseModel):
    """Real-time event streamed over SSE to the Glass-Box telemetry drawer."""

    session_id: str
    agent_name: str
    event_type: str
    provider: str = ""
    cached: bool = False
    latency_ms: int = 0
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime


class SessionMetricsDTO(BaseModel):
    """Aggregated engineering & quality metrics for a live session."""

    session_id: str
    total_calls: int
    critic_rejections: int
    cache_hits: int
    avg_latency_ms: float
    provider_counts: dict[str, int]
    events: list[TelemetryEventDTO]
