"""OpenAI extraction provider — one API call per invoice.

Sends the shared prompt, asks for JSON, and flattens the reply into the same
ExtractedFieldResult shape the stub produces, so the rest of the pipeline can't
tell which provider ran. Adding another vendor (Gemini, Claude, ...) means
copying this file, swapping the client call, and registering it in the factory
— nothing downstream changes.
"""
from __future__ import annotations

import json

from app.config import settings
from app.extraction.base import ExtractedFieldResult, Extractor
from app.extraction.prompt import SYSTEM_PROMPT, build_user_prompt

_LINE_FIELDS = ("sku", "description", "quantity", "unit_price", "line_total")


class OpenAIExtractor(Extractor):
    def __init__(self):
        # Imported here so the package is only required when this provider runs.
        from openai import OpenAI

        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is not set; cannot use the OpenAI provider.")
        self._client = OpenAI(api_key=settings.openai_api_key)
        self._model = settings.llm_model or "gpt-4o-mini"

    def extract(self, invoice_text: str) -> list[ExtractedFieldResult]:
        response = self._client.chat.completions.create(
            model=self._model,
            temperature=0,  # deterministic transcription, not creativity
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_user_prompt(invoice_text)},
            ],
        )
        raw = response.choices[0].message.content or "{}"
        return _parse(raw)


def _parse(raw: str) -> list[ExtractedFieldResult]:
    """Turn the model's JSON into flat field results. Never raises on messy
    output — a value it couldn't produce simply comes through low-confidence."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return []

    out: list[ExtractedFieldResult] = []

    for field in data.get("fields", []):
        out.append(ExtractedFieldResult(
            field_name=str(field.get("name", "")).strip(),
            value=str(field.get("value", "")).strip(),
            confidence=_clamp(field.get("confidence")),
            source_text=str(field.get("source_text", "")),
        ))

    for position, line in enumerate(data.get("lines", []), start=1):
        number = line.get("line_number")
        if not (isinstance(number, int) or (isinstance(number, str) and number.strip().isdigit())):
            number = position  # model omitted or garbled it; keep the row
        prefix = f"line[{int(number)}]"
        confidence = _clamp(line.get("confidence"))
        source = str(line.get("source_text", ""))
        for key in _LINE_FIELDS:
            out.append(ExtractedFieldResult(
                field_name=f"{prefix}.{key}",
                value=str(line.get(key, "")).strip(),
                confidence=confidence,
                source_text=source,
            ))

    return [f for f in out if f.field_name]


def _clamp(value) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return 0.0  # unparseable confidence is treated as "unsure" -> review