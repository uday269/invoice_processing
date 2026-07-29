"""Stage 3 — fraud signals (FRD rules).

These look for patterns that suggest something is wrong even when the paperwork
is clean: a just-changed bank account, invoices sized to slip under an approval
ceiling, an unusual price jump, or a note pressing for a rushed wire. Most send
the invoice to escalation; FRD-07 only flags (it does not stop the pipeline).
"""
from __future__ import annotations

import datetime
import re

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed

BANK_CHANGE_WINDOW_DAYS = 30
STRUCTURING_WINDOW_DAYS = 30
STRUCTURING_MIN_COUNT = 3
PRICE_SPIKE_PCT = 25

# Approval-band ceilings, in cents. Structuring sizes invoices to 90-100% of one.
BAND_CEILINGS = (249999, 1000000, 5000000, 10000000)

_RUSH = re.compile(r"\b(wire|rush|urgent|immediately|expedite|asap|same day)\b", re.I)


def _dt(value: str | None) -> datetime.datetime | None:
    if not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _business_date(invoice) -> datetime.date | None:
    """The date the invoice is dated (its business date), not when it was
    processed. Fraud windows use this so they do not drift with the run time."""
    if invoice.invoice_date:
        try:
            return datetime.date.fromisoformat(invoice.invoice_date[:10])
        except ValueError:
            pass
    dt = _dt(invoice.received_at)
    return dt.date() if dt else None


def frd_01_bank_change(ctx: RuleContext) -> RuleResult:
    reference = _business_date(ctx.invoice)
    if not reference or not ctx.bank_changes:
        return passed("FRD-01", "No recent banking change")
    for change in ctx.bank_changes:
        changed = None
        try:
            changed = datetime.date.fromisoformat(change.changed_on[:10])
        except (ValueError, TypeError):
            continue
        if abs((reference - changed).days) <= BANK_CHANGE_WINDOW_DAYS:
            return fired("FRD-01", "escalated",
                         f"Vendor banking details changed {changed.isoformat()}, "
                         f"within {BANK_CHANGE_WINDOW_DAYS} days of this invoice")
    return passed("FRD-01", "No banking change within the window")


def frd_02_address_mismatch(ctx: RuleContext) -> RuleResult:
    # The remit-to address is not currently captured during extraction, so there
    # is nothing to compare. Kept as an explicit no-op for when it is added.
    return not_applicable("FRD-02", "Invoice address not captured for comparison")


def frd_03_structuring(ctx: RuleContext) -> RuleResult:
    reference = _business_date(ctx.invoice)
    if not reference or ctx.invoice.total_cents is None:
        return not_applicable("FRD-03", "No date or total to assess")

    window = [ctx.invoice]
    for other in ctx.recent_vendor_invoices:
        other_date = _business_date(other)
        if other_date and abs((reference - other_date).days) <= STRUCTURING_WINDOW_DAYS:
            window.append(other)

    for ceiling in BAND_CEILINGS:
        low = int(ceiling * 0.9)
        count = sum(
            1 for inv in window
            if inv.total_cents is not None and low <= inv.total_cents <= ceiling
        )
        if count >= STRUCTURING_MIN_COUNT:
            return fired("FRD-03", "escalated",
                         f"{count} invoices within {STRUCTURING_WINDOW_DAYS} days, each "
                         f"90-100% of the ${ceiling / 100:,.0f} ceiling")
    return passed("FRD-03", "No structuring pattern")


def frd_04_round_number(ctx: RuleContext) -> RuleResult:
    total = ctx.invoice.total_cents
    if total is None:
        return not_applicable("FRD-04", "No total")
    # A suspiciously round total ($100 multiple) with no itemisation to justify it.
    if not ctx.lines and total % 10000 == 0:
        return fired("FRD-04", "escalated",
                     f"Round total ${total / 100:,.0f} with no supporting line detail")
    return passed("FRD-04", "Total is itemised or not a round figure")


def frd_05_price_spike(ctx: RuleContext) -> RuleResult:
    for line in ctx.lines:
        if not line.sku or line.unit_price_cents is None:
            continue
        reference = ctx.contract_price(line.sku)
        if reference is None:
            reference = ctx.po_unit_price(line.sku)
        if reference is None or reference == 0:
            continue
        increase = (line.unit_price_cents - reference) / reference * 100
        if increase > PRICE_SPIKE_PCT:
            return fired("FRD-05", "escalated",
                         f"{line.sku} priced {increase:.0f}% above the reference price")
    return passed("FRD-05", "No unit price spike")


def frd_06_rush_language(ctx: RuleContext) -> RuleResult:
    notes = ctx.invoice.notes_raw or ""
    match = _RUSH.search(notes)
    if match:
        return fired("FRD-06", "escalated",
                     f"Notes press for rushed payment: '{match.group(0)}'")
    return passed("FRD-06", "No rush-payment language")


def frd_07_off_hours(ctx: RuleContext) -> RuleResult:
    received = ctx.received_at
    if not received:
        return not_applicable("FRD-07", "No receipt timestamp")
    weekend = received.weekday() >= 5
    off_hours = received.hour < 8 or received.hour >= 18
    if weekend or off_hours:
        when = "weekend" if weekend else "outside business hours"
        # Outcome "flag" is not a blocking status: recorded, pipeline continues.
        return fired("FRD-07", "flag", f"Received {when} ({received.isoformat()})")
    return passed("FRD-07", "Received during business hours")


RULES = [
    frd_01_bank_change,
    frd_02_address_mismatch,
    frd_03_structuring,
    frd_04_round_number,
    frd_05_price_spike,
    frd_06_rush_language,
    frd_07_off_hours,
]