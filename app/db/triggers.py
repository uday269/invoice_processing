"""Append-only enforcement, in the database itself.

An audit trail the application can quietly rewrite is not an audit trail.
These triggers make the history and rule-evaluation tables reject any UPDATE or
DELETE, so the guarantee holds even if future code is written carelessly.
"""
from sqlalchemy import text

APPEND_ONLY_TABLES = ("invoice_status_history", "rule_evaluation")


def _statements(table):
    return (
        f"CREATE TRIGGER IF NOT EXISTS {table}_no_update "
        f"BEFORE UPDATE ON {table} "
        f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;",
        f"CREATE TRIGGER IF NOT EXISTS {table}_no_delete "
        f"BEFORE DELETE ON {table} "
        f"BEGIN SELECT RAISE(ABORT, '{table} is append-only'); END;",
    )


def apply_append_only_guards(engine):
    """Install the triggers. Safe to run repeatedly."""
    with engine.begin() as conn:
        for table in APPEND_ONLY_TABLES:
            for statement in _statements(table):
                conn.execute(text(statement))