"""Gemini extraction provider — one API call per invoice.

Sends the shared prompt to Google's Gemini API, asks for JSON, and reuses the
OpenAI provider's parser so the reply flattens into identical
ExtractedFieldResult shapes — nothing downstream can tell which provider ran.
The Google SDK is imported lazily, so it is only required when this provider is
actually selected.
"""
from __future__ import annotations

from app.config import settings
from app.extraction.base import ExtractedFieldResult, Extractor
from app.extraction.prompt import SYSTEM_PROMPT, build_user_prompt
from app.extraction.providers.openai_provider import _parse


class GeminiExtractor(Extractor):
    def __init__(self):
        from google import genai

        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is not set; cannot use the Gemini provider.")
        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._model = settings.llm_model or "gemini-2.5-flash"

    def extract(self, invoice_text: str) -> list[ExtractedFieldResult]:
        from google.genai import types

        response = self._client.models.generate_content(
            model=self._model,
            contents=build_user_prompt(invoice_text),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=0,  # deterministic transcription, not creativity
                response_mime_type="application/json",
            ),
        )
        return _parse(response.text or "{}")