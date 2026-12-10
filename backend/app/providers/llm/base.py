from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(slots=True)
class LLMResponse:
    """Normalized structured response from any configured LLM provider."""

    content: str
    provider: str
    model: str
    cached: bool = False
    latency_ms: int = 0


class LLMProviderProtocol(Protocol):
    """Port implemented by Gemini, Groq, failover routers, and test mocks."""

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse: ...
