"""The extraction contract every LLM provider implements.

One method: given the plain text of one invoice, return the fields read from it,
each with a confidence score and the snippet of source text it came from. The
rest of the pipeline depends on this shape, never on a specific vendor — so
switching providers is a config change plus one adapter file, nothing more.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ExtractedFieldResult:
    """One field the model read off an invoice.

    field_name   canonical name, e.g. "total" or "line[2].unit_price"
    value        the value exactly as the model returned it, as text
    confidence   0.0 to 1.0; drives the review gate (D-12)
    source_text  the snippet the value was drawn from, shown to reviewers
    """
    field_name: str
    value: str
    confidence: float
    source_text: str = ""


class Extractor(ABC):
    """A provider that turns one invoice's text into structured fields.

    To add a provider (OpenAI, Gemini, Claude, ...): create a subclass in
    app/extraction/providers/, implement extract(), and register it in the
    factory. No other file changes.
    """

    @abstractmethod
    def extract(self, invoice_text: str) -> list[ExtractedFieldResult]:
        """Read one invoice's text and return its fields. Never raises on a
        merely-unreadable field — it returns that field with low confidence so
        the review gate can catch it."""
        raise NotImplementedError