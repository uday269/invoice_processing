"""Stage 5 — three-way match (MAT rules).

The heart of AP control: does the invoice agree with what was ordered (the PO)
and what arrived (the receiving report)? A missing PO from a contracted vendor
is a fixable omission and goes back for the reference; a missing PO with no
contract behind it is an unauthorised purchase and is denied. Partial or damaged
receipts, or invoiced quantities beyond what was received, pull in a human.
"""
from __future__ import annotations

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed


def mat_01_purchase_order(ctx: RuleContext) -> RuleResult:
    if ctx.purchase_order is not None:
        return passed("MAT-01", f"Matched to {ctx.purchase_order.po_number}")
    # No PO linked. A contract authorises the spend, so the missing PO is a
    # documentation gap — return it. No PO and no contract is unauthorised.
    if ctx.contract is not None:
        return fired("MAT-01", "returned_to_vendor",
                     "No purchase order on the invoice; vendor is under contract, "
                     "returned to obtain the PO reference")
    return fired("MAT-01", "denied",
                 "No purchase order and no contract; the purchase is unauthorised")


def mat_02_po_approved(ctx: RuleContext) -> RuleResult:
    po = ctx.purchase_order
    if po is None:
        return not_applicable("MAT-02", "No PO to check")
    if not po.is_approved:
        return fired("MAT-02", "denied", f"{po.po_number} exists but is not approved")
    return passed("MAT-02", "PO is approved")


def mat_03_receiving(ctx: RuleContext) -> RuleResult:
    if ctx.purchase_order is None:
        return not_applicable("MAT-03", "No PO to receive against")
    if not ctx.receiving_reports:
        return fired("MAT-03", "denied",
                     f"No receiving report for {ctx.purchase_order.po_number}")
    return passed("MAT-03", "Receiving report present")


def mat_04_partial(ctx: RuleContext) -> RuleResult:
    if any(r.is_partial for r in ctx.receiving_reports):
        return fired("MAT-04", "manual_review", "Receiving report shows a partial shipment")
    return passed("MAT-04", "Shipment received in full")


def mat_05_over_received(ctx: RuleContext) -> RuleResult:
    if not ctx.receiving_reports:
        return not_applicable("MAT-05", "No receiving report to compare")
    for line in ctx.lines:
        if not line.sku or line.quantity is None:
            continue
        received = ctx.received_quantity(line.sku)
        if line.quantity > received:
            return fired("MAT-05", "warehouse_check",
                         f"{line.sku}: invoiced {line.quantity:g} exceeds received "
                         f"{received:g}")
    return passed("MAT-05", "Invoiced quantities within what was received")


def mat_06_multiple_po(ctx: RuleContext) -> RuleResult:
    # The data model links one PO per invoice (D-16), so this cannot arise from
    # stored data. Kept explicit for when multi-PO invoices are supported.
    return not_applicable("MAT-06", "One PO per invoice by design")


def mat_07_damage(ctx: RuleContext) -> RuleResult:
    if any(r.has_damage for r in ctx.receiving_reports):
        return fired("MAT-07", "manual_review", "Receiving report notes damaged goods")
    return passed("MAT-07", "No damage noted")


def mat_08_unauthorised_items(ctx: RuleContext) -> RuleResult:
    if ctx.purchase_order is None:
        return not_applicable("MAT-08", "No PO; handled by MAT-01")
    po_skus = {line.sku for line in ctx.po_lines if line.sku}
    for line in ctx.lines:
        if not line.sku:
            continue
        if line.sku not in po_skus and ctx.contract_price(line.sku) is None:
            return fired("MAT-08", "denied",
                         f"{line.sku} is not on the PO or any contract")
    return passed("MAT-08", "All items authorised by the PO or contract")


RULES = [
    mat_01_purchase_order,
    mat_02_po_approved,
    mat_03_receiving,
    mat_04_partial,
    mat_05_over_received,
    mat_06_multiple_po,
    mat_07_damage,
    mat_08_unauthorised_items,
]