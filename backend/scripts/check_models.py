"""Diagnostic script to verify .env keys and list available Gemini & Groq models."""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from google import genai
from groq import Groq

from app.core.config import Settings
from app.providers.llm.gemini_adapter import GeminiAdapter
from app.providers.llm.groq_adapter import GroqAdapter


def _mask(key: str) -> str:
    cleaned = key.strip()
    if not cleaned:
        return "<EMPTY>"
    if len(cleaned) <= 8:
        return "***"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


async def main() -> None:
    settings = Settings()
    print(f"GEMINI_API_KEY: {_mask(settings.gemini_api_key)} | model={settings.gemini_model}")
    print(f"GROQ_API_KEY:   {_mask(settings.groq_api_key)} | model={settings.groq_model}")
    print("-" * 60)

    if settings.gemini_api_key.strip():
        try:
            client = genai.Client(api_key=settings.gemini_api_key.strip())
            models = [m.name for m in client.models.list()]
            print(f"Gemini models ({len(models)}):", models[:15])
            res = await GeminiAdapter(
                settings.gemini_api_key.strip(), settings.gemini_model
            ).generate_json(
                system_prompt="Return JSON with key ok=true.",
                user_prompt="Ping",
                json_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
            )
            print("Gemini JSON test OK:", json.loads(res.content))
        except Exception as exc:
            print("Gemini error:", exc)

    print("-" * 60)

    if settings.groq_api_key.strip():
        try:
            client = Groq(api_key=settings.groq_api_key.strip())
            models = [m.id for m in client.models.list().data]
            print(f"Groq models ({len(models)}):", models)
            res = await GroqAdapter(
                settings.groq_api_key.strip(), settings.groq_model
            ).generate_json(
                system_prompt="Return JSON with key ok=true.",
                user_prompt="Ping",
                json_schema={"type": "object", "properties": {"ok": {"type": "boolean"}}},
            )
            print("Groq JSON test OK:", json.loads(res.content))
        except Exception as exc:
            print("Groq error:", exc)


if __name__ == "__main__":
    asyncio.run(main())
