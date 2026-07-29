"""Run the rule engine over every invoice waiting in 'evaluating'.

    python -m scripts.evaluate

Prints each invoice's final status and the rule that decided it, then a summary
by status. The database must be seeded and have invoices already extracted
(run scripts.process_inbox first).
"""
from __future__ import annotations

from sqlalchemy import func

from app.database import SessionLocal
from app.models.operational import Invoice, InvoiceStatusHistory
from app.rules.engine import evaluate_all


def main() -> None:
    session = SessionLocal()
    try:
        waiting = session.query(Invoice).filter(Invoice.status == "evaluating").count()
        if waiting == 0:
            print("No invoices are waiting in 'evaluating'. Run scripts.process_inbox first.")
            return

        results = evaluate_all(session)
        print(f"Evaluated {len(results)} invoice(s):\n")

        for invoice, outcome in results:
            history = (
                session.query(InvoiceStatusHistory)
                .filter(InvoiceStatusHistory.invoice_id == invoice.id)
                .order_by(InvoiceStatusHistory.id.desc())
                .first()
            )
            rule = history.rule_code if history and history.rule_code else "-"
            total = f"${invoice.total_cents / 100:,.2f}" if invoice.total_cents is not None else "-"
            print(f"  {invoice.invoice_number:14} {total:>13}  ->  {outcome:18} [{rule}]")
            if history and history.reason:
                print(f"                                     {history.reason}")

        print("\nOutcome summary:")
        rows = (
            session.query(Invoice.status, func.count())
            .group_by(Invoice.status)
            .order_by(func.count().desc())
            .all()
        )
        for status, count in rows:
            print(f"  {count:>3}  {status}")
    finally:
        session.close()


if __name__ == "__main__":
    main()