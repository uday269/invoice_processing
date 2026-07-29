"""Stage 1 — completeness (VAL rules).

The first gate: is the document itself well formed? Missing core fields go back
to the vendor; amounts that do not add up, a future date, or a foreign currency
need a human; an invoice submitted long after the goods arrived is denied.
"""
from __future__ import annotations

import datetime

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed

RECONCILE_TOLERANCE_CENTS = 1  # a one-cent rounding difference is acceptable
MAX_AGE_DAYS = 180


def val_01_required_fields(ctx: RuleContext) -> RuleResult:
    invoice = ctx.invoice
    missing = []
    if not invoice.invoice_number or invoice.invoice_number == "(unreadable)":
        missing.append("invoice number")
    if not invoice.invoice_date:
        missing.append("invoice date")
    if invoice.total_cents is None:
        missing.append("total")
    if missing:
        return fired("VAL-01", "returned_to_vendor",
                     "Missing required field(s): " + ", ".join(missing))
    return passed("VAL-01", "All required fields present")


def val_02_reconciliation(ctx: RuleContext) -> RuleResult:
    invoice = ctx.invoice
    if invoice.total_cents is None or invoice.subtotal_cents is None:
        return not_applicable("VAL-02", "Subtotal or total absent; cannot reconcile")
    computed = invoice.subtotal_cents + (invoice.freight_cents or 0) + (invoice.tax_cents or 0)
    difference = abs(computed - invoice.total_cents)
    if difference > RECONCILE_TOLERANCE_CENTS:
        return fired("VAL-02", "manual_review",
                     f"Subtotal plus freight plus tax ({computed}) does not match "
                     f"total ({invoice.total_cents}); off by {difference} cents")
    return passed("VAL-02", "Amounts reconcile")


def val_03_future_date(ctx: RuleContext) -> RuleResult:
    invoice_date = ctx.invoice_date
    received = ctx.received_at
    if not invoice_date or not received:
        return not_applicable("VAL-03", "No date to check")
    if invoice_date > received.date():
        return fired("VAL-03", "manual_review",
                     f"Invoice date {invoice_date.isoformat()} is after receipt "
                     f"{received.date().isoformat()}")
    return passed("VAL-03", "Invoice date is not in the future")


def val_04_currency(ctx: RuleContext) -> RuleResult:
    currency = (ctx.invoice.currency or "USD").upper()
    if currency != "USD":
        return fired("VAL-04", "manual_review", f"Currency is {currency}, not USD")
    return passed("VAL-04", "Currency is USD")


def val_05_age(ctx: RuleContext) -> RuleResult:
    submission = ctx.received_at
    if not submission or not ctx.receiving_reports:
        return not_applicable("VAL-05", "Cannot determine the goods-receipt date")
    receipt_dates = []
    for report in ctx.receiving_reports:
        try:
            receipt_dates.append(datetime.date.fromisoformat(report.received_on[:10]))
        except (ValueError, TypeError):
            continue
    if not receipt_dates:
        return not_applicable("VAL-05", "No valid receipt date")
    age_days = (submission.date() - min(receipt_dates)).days
    if age_days > MAX_AGE_DAYS:
        return fired("VAL-05", "denied",
                     f"Invoice received {age_days} days after goods receipt "
                     f"(limit {MAX_AGE_DAYS})")
    return passed("VAL-05", f"Within the age limit ({age_days} days)")


# Evaluated in order; the engine stops at the first blocking result.
RULES = [
    val_01_required_fields,
    val_02_reconciliation,
    val_03_future_date,
    val_04_currency,
    val_05_age,
]