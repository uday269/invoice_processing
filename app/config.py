"""Configuration, read once from the environment.

Thresholds that the policy fixes (the auto-accept confidence, the auto-approval
ceiling) live here as named settings rather than as literals scattered through
the code, so a policy change is a single edit.
"""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    # Storage. Defaults to a file next to the code; override for PostgreSQL.
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'invoices.db'}")

    # Confidence gate (D-12). At or above accept, a field is trusted; below
    # floor it is blanked and required; between, it is flagged for review.
    confidence_auto_accept: float = float(os.getenv("CONFIDENCE_AUTO_ACCEPT", "0.90"))
    confidence_floor: float = float(os.getenv("CONFIDENCE_FLOOR", "0.70"))

    # Auto-approval ceiling in cents (AUTO-01): totals below this may clear.
    auto_approve_limit_cents: int = int(os.getenv("AUTO_APPROVE_LIMIT_CENTS", "100000"))

    # Intake folders watched and written by the pipeline.
    inbox_dir: Path = field(default_factory=lambda: Path(os.getenv("INBOX_DIR", str(BASE_DIR / "data" / "inbox"))))
    archive_dir: Path = field(default_factory=lambda: Path(os.getenv("ARCHIVE_DIR", str(BASE_DIR / "data" / "archive"))))
    rejected_dir: Path = field(default_factory=lambda: Path(os.getenv("REJECTED_DIR", str(BASE_DIR / "data" / "rejected"))))

    # One model call per invoice, at extraction time. Key comes from the env.
    # One model call per invoice, at extraction time. Key comes from the env.
    llm_provider: str = os.getenv("LLM_PROVIDER", "stub")  # stub | openai | ...
    llm_model: str = os.getenv("LLM_MODEL", "")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    
settings = Settings()