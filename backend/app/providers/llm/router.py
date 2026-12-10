import hashlib
import json
import logging
from typing import Any

from app.core.config import Settings
from app.core.exceptions import ExternalServiceError
from app.modules.learners.repository import TelemetryMetricRepositoryProtocol
from app.providers.llm.base import LLMProviderProtocol, LLMResponse
from app.providers.llm.gemini_adapter import GeminiAdapter
from app.providers.llm.groq_adapter import GroqAdapter

logger = logging.getLogger(__name__)


def _strip_markdown_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


class FailoverCachedLLMRouter:
    """Routes structured JSON requests across Gemini <-> Groq with SQLite prompt caching."""

    def __init__(
        self,
        providers: list[tuple[str, LLMProviderProtocol]],
        cache_repo: TelemetryMetricRepositoryProtocol | None = None,
    ) -> None:
        self._providers = providers
        self._cache_repo = cache_repo

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        cache_repo: TelemetryMetricRepositoryProtocol | None = None,
    ) -> "FailoverCachedLLMRouter":
        providers: list[tuple[str, LLMProviderProtocol]] = []
        if settings.gemini_api_key.strip():
            providers.append(
                ("gemini", GeminiAdapter(settings.gemini_api_key, settings.gemini_model))
            )
        if settings.groq_api_key.strip():
            providers.append(("groq", GroqAdapter(settings.groq_api_key, settings.groq_model)))
        return cls(providers=providers, cache_repo=cache_repo)

    @staticmethod
    def _compute_hash(
        system_prompt: str, user_prompt: str, json_schema: dict[str, Any]
    ) -> str:
        payload = json.dumps(
            {
                "system": system_prompt,
                "user": user_prompt,
                "schema": json_schema,
            },
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        prompt_hash = self._compute_hash(system_prompt, user_prompt, json_schema)

        if self._cache_repo is not None:
            cached = await self._cache_repo.get_cached_response(prompt_hash)
            if cached is not None:
                provider, model, content = cached
                return LLMResponse(
                    content=content,
                    provider=provider,
                    model=model,
                    cached=True,
                    latency_ms=0,
                )

        if not self._providers:
            raise ExternalServiceError(
                "No LLM API keys configured. "
                "Set GEMINI_API_KEY and/or GROQ_API_KEY in backend/.env."
            )

        errors: list[str] = []
        for name, provider in self._providers:
            try:
                res = await provider.generate_json(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    json_schema=json_schema,
                    max_output_tokens=max_output_tokens,
                )
                cleaned = _strip_markdown_fences(res.content)
                # Only cache syntactically valid JSON so malformed outputs never poison cache
                try:
                    json.loads(cleaned)
                    if self._cache_repo is not None:
                        await self._cache_repo.put_cached_response(
                            prompt_hash=prompt_hash,
                            provider=res.provider,
                            model=res.model,
                            response_json=cleaned,
                        )
                except json.JSONDecodeError:
                    pass
                return LLMResponse(
                    content=cleaned,
                    provider=res.provider,
                    model=res.model,
                    cached=False,
                    latency_ms=res.latency_ms,
                )
            except Exception as exc:
                logger.warning("LLM provider '%s' failed: %s", name, exc)
                errors.append(f"{name}: {exc}")

        raise ExternalServiceError(
            "All configured LLM providers failed.",
            details={"provider_errors": errors},
        )
