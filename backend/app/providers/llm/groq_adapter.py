import json
import time
from typing import Any

from groq import AsyncGroq

from app.providers.llm.base import LLMResponse


class GroqAdapter:
    """Groq free-tier adapter using AsyncGroq chat completions with JSON mode."""

    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile") -> None:
        self._client = AsyncGroq(api_key=api_key)
        self._model = model

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        schema_note = (
            "\n\nRespond strictly with a single valid JSON object matching this JSON Schema:\n"
            f"{json.dumps(json_schema)}"
        )
        start = time.perf_counter()
        completion = await self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": f"{system_prompt}{schema_note}"},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
            max_tokens=max_output_tokens,
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        content = ""
        if completion.choices:
            content = completion.choices[0].message.content or ""
        return LLMResponse(
            content=content,
            provider="groq",
            model=self._model,
            cached=False,
            latency_ms=elapsed_ms,
        )
