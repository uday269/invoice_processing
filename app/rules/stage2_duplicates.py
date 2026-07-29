"""Stage 2 — duplicates (DUP rules).

DUP-01 is enforced first at intake (the pipeline rejects a resubmission before
it becomes an invoice), so here it is a defence-in-depth check that also leaves
an audit record. DUP-02 catches the subtler case: the same vendor billing the
same amount twice within a week under different invoice numbers.
"""
from __future__ import annotations

import datetime

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed

NEAR_WINDOW_DAYS = 7
# Prior invoices in these states no longer "hold" a number (matches intake).
_INACTIVE = {"denied", "voided", "returned_to_vendor"}


def _as_date(invoice) -> datetime.date | None:
    for value in (invoice.invoice_date, invoice.received_at):
        if value:
            try:
                return datetime.date.fromisoformat(value[:10])
            except ValueError:
                continue
    return None


def dup_01_exact(ctx: RuleContext) -> RuleResult:
    number = ctx.invoice.invoice_number
    if not number or number == "(unreadable)":
        return not_applicable("DUP-01", "No invoice number to compare")
    for other in ctx.recent_vendor_invoices:
        if other.status in _INACTIVE:
            continue
        if other.invoice_number == number:
            return fired("DUP-01", "denied",
                         f"Invoice number {number} already exists for this vendor "
                         f"(invoice #{other.id})")
    return passed("DUP-01", "No prior live invoice with this number")


def dup_02_near_duplicate(ctx: RuleContext) -> RuleResult:
    invoice = ctx.invoice
    this_date = ctx.invoice_date or (ctx.received_at.date() if ctx.received_at else None)
    if invoice.total_cents is None or this_date is None:
        return not_applicable("DUP-02", "Missing total or date")
    for other in ctx.recent_vendor_invoices:
        if other.status in _INACTIVE or other.invoice_number == invoice.invoice_number:
            continue
        if other.total_cents != invoice.total_cents:
            continue
        other_date = _as_date(other)
        if other_date and abs((this_date - other_date).days) <= NEAR_WINDOW_DAYS:
            return fired("DUP-02", "manual_review",
                         f"Same vendor and total ({invoice.total_cents} cents) as "
                         f"invoice #{other.id} within {NEAR_WINDOW_DAYS} days")
    return passed("DUP-02", "No near-duplicate found")


RULES = [
    dup_01_exact,
    dup_02_near_duplicate,
]