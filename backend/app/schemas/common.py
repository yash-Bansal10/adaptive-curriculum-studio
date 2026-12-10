from typing import Any

from pydantic import BaseModel


class ErrorDetail(BaseModel):
    """Machine-readable and human-readable error payload."""

    code: str
    message: str
    details: Any | None = None


class APIErrorResponse(BaseModel):
    """Uniform error envelope returned by every API failure."""

    error: ErrorDetail


class HealthResponse(BaseModel):
    """Readiness response for /api/health."""

    status: str
    database: str
