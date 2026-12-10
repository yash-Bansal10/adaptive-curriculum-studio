from pydantic import BaseModel, ValidationError

from app.core.exceptions import ExternalServiceError
from app.modules.telemetry.service import TelemetryService
from app.providers.llm.base import LLMProviderProtocol


def wrap_untrusted_context(name: str, content: str) -> str:
    """Wrap untrusted PDF chunks or student text to mitigate indirect prompt injection."""
    safe_name = "".join(ch for ch in name if ch.isalnum() or ch in ("_", "-")) or "context"
    sanitized = content.replace("</untrusted_context>", "[/untrusted_context]")
    return f'<untrusted_context name="{safe_name}">\n{sanitized}\n</untrusted_context>'


class StructuredAgentRunner:
    """Single DRY runner handling schema validation, JSON retry, and SSE telemetry."""

    def __init__(self, llm: LLMProviderProtocol, telemetry: TelemetryService) -> None:
        self._llm = llm
        self._telemetry = telemetry

    async def run_structured[T: BaseModel](
        self,
        session_id: str,
        agent_name: str,
        system_prompt: str,
        user_prompt: str,
        output_schema: type[T],
        max_output_tokens: int = 2048,
    ) -> T:
        await self._telemetry.emit(session_id, agent_name, "started")
        schema = output_schema.model_json_schema()

        prompt_to_send = user_prompt
        last_error: Exception | None = None

        for attempt in range(2):
            raw = await self._llm.generate_json(
                system_prompt=system_prompt,
                user_prompt=prompt_to_send,
                json_schema=schema,
                max_output_tokens=max_output_tokens,
            )
            try:
                parsed = output_schema.model_validate_json(raw.content)
                await self._telemetry.emit(
                    session_id=session_id,
                    agent_name=agent_name,
                    event_type="completed",
                    provider=raw.provider,
                    cached=raw.cached,
                    latency_ms=raw.latency_ms,
                )
                return parsed
            except ValidationError as exc:
                last_error = exc
                if attempt == 0:
                    prompt_to_send = (
                        f"{user_prompt}\n\nYour previous JSON failed schema validation:\n"
                        f"{exc}\nReturn ONLY valid JSON conforming strictly to the schema."
                    )

        await self._telemetry.emit(
            session_id=session_id,
            agent_name=agent_name,
            event_type="failed",
            details={"error": str(last_error)},
        )
        raise ExternalServiceError(
            f"{agent_name} produced invalid structured output.",
            details={"validation_error": str(last_error)},
        )
