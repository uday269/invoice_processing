"""Process every file waiting in the inbox.

    python -m scripts.process_inbox

For each PDF: run the extraction pipeline, then move the file to archive/ on
success or rejected/ on failure or duplicate. Non-PDF files are rejected
untouched. The database must already be initialised and seeded, since the
pipeline resolves vendors and POs against the reference data.
"""
from __future__ import annotations

import shutil
from pathlib import Path

from app.config import settings
from app.database import SessionLocal
from app.extraction.pipeline import process_pdf

# Outcomes that mean the file should not stay as a live invoice document.
_REJECT_OUTCOMES = {"extraction_failed", "duplicate"}


def _move(path: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    destination = target_dir / path.name
    if destination.exists():
        destination.unlink()  # replace an earlier copy so re-runs stay clean
    shutil.move(str(path), str(destination))


def main() -> None:
    inbox = Path(settings.inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)

    files = sorted(p for p in inbox.iterdir() if p.is_file())
    if not files:
        print(f"Inbox is empty: {inbox}")
        return

    processed = 0
    for path in files:
        if path.suffix.lower() != ".pdf":
            _move(path, Path(settings.rejected_dir))
            print(f"  rejected   {path.name}  (not a PDF)")
            continue

        session = SessionLocal()
        try:
            result = process_pdf(path, session)
        except Exception as exc:  # keep one bad file from stopping the batch
            session.rollback()
            _move(path, Path(settings.rejected_dir))
            print(f"  error      {path.name}  ({exc})")
            continue
        finally:
            session.close()

        if result.outcome in _REJECT_OUTCOMES:
            _move(path, Path(settings.rejected_dir))
        else:
            _move(path, Path(settings.archive_dir))
        processed += 1
        label = result.outcome.replace("_", " ")
        invoice = f"#{result.invoice_id}" if result.invoice_id else "-"
        print(f"  {label:14} {path.name:24} invoice {invoice}")

    print(f"\nDone. {processed} file(s) processed, results above.")


if __name__ == "__main__":
    main()