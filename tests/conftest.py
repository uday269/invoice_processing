"""Shared test fixtures for the invoice processing suite.

Everything here runs offline and free: a throwaway SQLite database and the stub
extraction provider (no API key). Each test gets a freshly built, freshly seeded
database, so no test can leak state into another.

Storage is redirected to a temporary directory *before* any application module
is imported. app.config reads the environment on import and app.database builds
its engine from it, so the redirect has to happen first. python-dotenv loads
with override disabled, so these values win over any local .env — a test run
never touches the real invoices.db or the data/ folders in the repository.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

# ---------------------------------------------------------------------------
# Redirect all storage to throwaway locations BEFORE importing the app.
# ---------------------------------------------------------------------------
_TMP = Path(tempfile.mkdtemp(prefix="invoice_tests_"))
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ["INBOX_DIR"] = str(_TMP / "inbox")
os.environ["ARCHIVE_DIR"] = str(_TMP / "archive")
os.environ["REJECTED_DIR"] = str(_TMP / "rejected")
os.environ["LLM_PROVIDER"] = "stub"  # never call a real model in a test
for _sub in ("inbox", "archive", "rejected"):
    (_TMP / _sub).mkdir(exist_ok=True)

# Safe to import application modules now that the environment is set.
from app.database import Base, engine, SessionLocal  # noqa: E402
from app.db.triggers import apply_append_only_guards  # noqa: E402
import app.models  # noqa: E402,F401  (registers every table on Base.metadata)
from scripts.seed import seed  # noqa: E402


def _rebuild_schema() -> None:
    """Drop and recreate every table, then reinstall the append-only guards.

    Dropping the tables is how a test resets cleanly: the history and
    rule_evaluation tables reject row DELETEs by trigger, so their rows can't be
    cleared — but dropping the whole table is DDL and is allowed. Recreating the
    schema and reinstalling the guards gives each test an identical clean slate.
    """
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    apply_append_only_guards(engine)


@pytest.fixture()
def db_session():
    """A fresh, seeded database for one test.

    Yields an open session against a database that already contains the standard
    seed: departments, users, vendors, purchase orders with lines and receiving
    reports, the fifty-rule catalogue, and the two historical Redrock invoices
    that arm the structuring scenario. The session is closed afterwards.
    """
    _rebuild_schema()
    session = SessionLocal()
    try:
        seed(session)
        yield session
    finally:
        session.rollback()
        session.close()