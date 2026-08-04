"""Provider factory — the one place that maps a name to an extractor.

The pipeline calls get_extractor(); it never imports a provider directly. So
choosing or changing the model is a single line in .env (LLM_PROVIDER), and
adding a provider is one new entry in the registry below. Default is the stub,
which needs no key — the repo runs, and the tests pass, with nothing configured.
"""
from __future__ import annotations

from app.config import settings
from app.extraction.base import Extractor
from app.extraction.providers.stub import StubExtractor


def _make_openai() -> Extractor:
    # Imported lazily so its SDK is only needed when actually selected.
    from app.extraction.providers.openai_provider import OpenAIExtractor
    return OpenAIExtractor()

def _make_gemini() -> Extractor:
    from app.extraction.providers.gemini_provider import GeminiExtractor
    return GeminiExtractor()


# name (as set in LLM_PROVIDER) -> how to build it.
# To add Gemini/Claude/etc.: write the adapter, then add one line here.
_REGISTRY = {
    "stub": StubExtractor,
    "openai": _make_openai,
    "gemini": _make_gemini,
}


def get_extractor(name: str | None = None) -> Extractor:
    """Return the configured provider. Falls back to the stub for an unknown or
    empty name, so a missing setting degrades to 'runs offline', not a crash."""
    key = (name or settings.llm_provider or "stub").strip().lower()
    builder = _REGISTRY.get(key, StubExtractor)
    return builder()


def available_providers() -> list[str]:
    return sorted(_REGISTRY)