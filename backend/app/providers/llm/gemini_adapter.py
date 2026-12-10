import json
import time
from typing import Any

from google import genai
from google.genai import types

from app.providers.llm.base import LLMResponse


class GeminiAdapter:
    """Google Gemini free-tier adapter using google-genai async client."""

    def __init__(self, api_key: str, model: str = "gemini-3.5-flash-lite") -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def generate_json(
        self,
        system_prompt: str,
        user_prompt: str,
        json_schema: dict[str, Any],
        max_output_tokens: int = 2048,
    ) -> LLMResponse:
        schema_note = (
            "\n\nRespond strictly with valid JSON matching this JSON Schema:\n"
            f"{json.dumps(json_schema)}"
        )
        start = time.perf_counter()
        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=f"{system_prompt}{schema_note}",
                response_mime_type="application/json",
                temperature=0.2,
                max_output_tokens=max_output_tokens,
            ),
        )
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return LLMResponse(
            content=response.text or "",
            provider="gemini",
            model=self._model,
            cached=False,
            latency_ms=elapsed_ms,
        )
