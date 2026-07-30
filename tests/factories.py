"""Builders that put an invoice in front of the rule engine.

A rule test needs one thing: an invoice sitting in the ``evaluating`` state with
known values, linked to the seeded vendor and purchase order it concerns. These
helpers build exactly that, directly, without running the PDF/OCR/extraction
pipeline — so a rule test exercises the rules and nothing else.

Vendors are resolved by ``vendor_code`` and purchase orders by ``po_number``,
the same identifiers the seed uses, so a test reads like the scenario it encodes:
``make_evaluating_invoice(session, invoice_number="INV-2604", vendor_code="SUMMIT",
po_number="PO-4041", total_cents=482000)``.
"""
from __future__ import annotations

from app.models.operational import Invoice, InvoiceLine, InvoiceStatusHistory
from app.models.reference import PurchaseOrder, Vendor


def make_evaluating_invoice(
    session,
    *,
    invoice_number: str,
    vendor_code: str | None = None,
    po_number: str | None = None,
    total_cents: int | None = None,
    subtotal_cents: int | None = None,
    freight_cents: int | None = None,
    tax_cents: int | None = None,
    currency: str = "USD",
    invoice_date: str = "2026-07-15",
    received_at: str | None = None,
    payment_terms: str | None = None,
    discount_percent: float | None = None,
    discount_deadline: str | None = None,
    notes_raw: str | None = None,
    lines: list[dict] | None = None,
    status: str = "evaluating",
    created_by: int | None = None,
) -> Invoice:
    """Create and persist one invoice ready for evaluation, and return it.

    Only ``invoice_number`` is required. ``vendor_code`` and ``po_number``, when
    given, are looked up in the seeded data and linked; passing a code that was
    not seeded is a test error and raises. If ``total_cents`` is omitted it is
    computed from the subtotal, freight and tax when those are supplied, so a
    reconciling invoice (VAL-02) can be written by giving the parts alone.

    ``received_at`` defaults to noon UTC on the invoice date, keeping the fraud
    windows (which key off the invoice's own date, not the clock) reproducible.
    """
    vendor = None
    if vendor_code is not None:
        vendor = session.query(Vendor).filter_by(vendor_code=vendor_code).one()

    purchase_order = None
    if po_number is not None:
        purchase_order = session.query(PurchaseOrder).filter_by(po_number=po_number).one()

    if total_cents is None and subtotal_cents is not None:
        total_cents = subtotal_cents + (freight_cents or 0) + (tax_cents or 0)

    if received_at is None:
        received_at = f"{invoice_date}T12:00:00+00:00"

    invoice = Invoice(
        vendor_id=vendor.id if vendor else None,
        purchase_order_id=purchase_order.id if purchase_order else None,
        invoice_number=invoice_number,
        invoice_date=invoice_date,
        currency=currency,
        subtotal_cents=subtotal_cents,
        freight_cents=freight_cents,
        tax_cents=tax_cents,
        total_cents=total_cents,
        payment_terms=payment_terms,
        discount_percent=discount_percent,
        discount_deadline=discount_deadline,
        notes_raw=notes_raw,
        status=status,
        source_file=f"test://{invoice_number}",
        received_at=received_at,
        created_by=created_by,
    )
    session.add(invoice)
    session.flush()  # assigns invoice.id for the line foreign keys

    for index, line in enumerate(lines or [], start=1):
        session.add(InvoiceLine(
            invoice_id=invoice.id,
            line_number=line.get("line_number", index),
            sku=line.get("sku"),
            description=line.get("description"),
            quantity=line.get("quantity"),
            unit_price_cents=line.get("unit_price_cents"),
            line_total_cents=line.get("line_total_cents"),
            line_tax_cents=line.get("line_tax_cents"),
        ))

    session.commit()
    return invoice


def firing_rule(session, invoice: Invoice) -> str | None:
    """Return the rule_code recorded on the invoice's most recent status change.

    The engine writes the deciding rule onto the status-history row it appends
    when an invoice resolves, so this is how a test names the rule that fired —
    e.g. asserting an invoice both landed in ``denied`` *and* did so via MAT-01.
    """
    row = (
        session.query(InvoiceStatusHistory)
        .filter(InvoiceStatusHistory.invoice_id == invoice.id)
        .order_by(InvoiceStatusHistory.id.desc())
        .first()
    )
    return row.rule_code if row else None