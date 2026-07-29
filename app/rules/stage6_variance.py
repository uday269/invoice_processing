"""Stage 6 — variance (VAR rules).

With the match confirmed, do the numbers agree with the agreement? Small unit
price differences pass, moderate ones get a review, large ones are denied. The
invoice total is checked against the PO total both ways, freight against the
agreed cap, and any credit memo is surfaced for a human.
"""
from __future__ import annotations

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed

UNIT_LOW_PCT = 2.0
UNIT_HIGH_PCT = 5.0
TOTAL_PCT = 5.0

# Reserved contract-price SKU that stores an agreed freight cap (in cents).
FREIGHT_CAP_SKU = "__FREIGHT_CAP__"


def _worst_unit_over(ctx: RuleContext):
    """Largest positive unit-price variance vs the reference (contract, then PO)."""
    worst_pct = 0.0
    worst_sku = None
    for line in ctx.lines:
        if not line.sku or line.unit_price_cents is None:
            continue
        reference = ctx.contract_price(line.sku)
        if reference is None:
            reference = ctx.po_unit_price(line.sku)
        if reference is None or reference == 0:
            continue
        pct = (line.unit_price_cents - reference) / reference * 100
        if pct > worst_pct:
            worst_pct, worst_sku = pct, line.sku
    return worst_pct, worst_sku


def var_01_within_tolerance(ctx: RuleContext) -> RuleResult:
    worst, _ = _worst_unit_over(ctx)
    if worst < UNIT_LOW_PCT:
        return passed("VAR-01", f"Unit prices within {UNIT_LOW_PCT:.0f}% of reference")
    return not_applicable("VAR-01", "Variance exceeds tolerance; see VAR-02/03")


def var_02_moderate(ctx: RuleContext) -> RuleResult:
    worst, sku = _worst_unit_over(ctx)
    if UNIT_LOW_PCT <= worst <= UNIT_HIGH_PCT:
        return fired("VAR-02", "manual_review",
                     f"{sku} unit price {worst:.1f}% above reference")
    return not_applicable("VAR-02", "Not in the 2-5% band")


def var_03_high(ctx: RuleContext) -> RuleResult:
    worst, sku = _worst_unit_over(ctx)
    if worst > UNIT_HIGH_PCT:
        return fired("VAR-03", "denied",
                     f"{sku} unit price {worst:.1f}% above reference")
    return not_applicable("VAR-03", "Not above 5%")


def var_04_over_po(ctx: RuleContext) -> RuleResult:
    po = ctx.purchase_order
    total = ctx.invoice.total_cents
    if po is None or total is None or not po.total_cents:
        return not_applicable("VAR-04", "No PO total to compare")
    pct = (total - po.total_cents) / po.total_cents * 100
    if pct > TOTAL_PCT:
        return fired("VAR-04", "denied", f"Invoice total {pct:.1f}% above the PO total")
    return passed("VAR-04", f"Invoice total within {TOTAL_PCT:.0f}% of PO ({pct:+.1f}%)")


def var_05_freight(ctx: RuleContext) -> RuleResult:
    cap = ctx.contract_price(FREIGHT_CAP_SKU)
    freight = ctx.invoice.freight_cents
    if cap is None or cap <= 0 or freight is None:
        return not_applicable("VAR-05", "No agreed freight cap")
    if freight > cap:
        over = (freight - cap) / cap * 100
        return fired("VAR-05", "manual_review",
                     f"Freight ${freight / 100:,.2f} exceeds the agreed "
                     f"${cap / 100:,.2f} cap ({over:.0f}% over)")
    return passed("VAR-05", "Freight within the agreed cap")


def var_06_credit_memo(ctx: RuleContext) -> RuleResult:
    for line in ctx.lines:
        if line.line_total_cents is not None and line.line_total_cents < 0:
            return fired("VAR-06", "manual_review", "Invoice includes a credit line")
    if "credit memo" in (ctx.invoice.notes_raw or "").lower():
        return fired("VAR-06", "manual_review", "Notes reference a credit memo")
    return passed("VAR-06", "No credit memo")


def var_07_under_po(ctx: RuleContext) -> RuleResult:
    po = ctx.purchase_order
    total = ctx.invoice.total_cents
    if po is None or total is None or not po.total_cents:
        return not_applicable("VAR-07", "No PO total to compare")
    pct = (po.total_cents - total) / po.total_cents * 100
    if pct > TOTAL_PCT:
        return fired("VAR-07", "manual_review", f"Invoice total {pct:.1f}% below the PO total")
    return passed("VAR-07", "Invoice total not materially below PO")


RULES = [
    var_01_within_tolerance,
    var_02_moderate,
    var_03_high,
    var_04_over_po,
    var_05_freight,
    var_06_credit_memo,
    var_07_under_po,
]