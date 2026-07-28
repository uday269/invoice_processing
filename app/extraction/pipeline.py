"""The extraction pipeline: one PDF in, one invoice (or a duplicate rejection) out.

Steps: read the text (pdfplumber or OCR), extract fields via the configured
provider, resolve the vendor and PO, reject an incoming duplicate, then persist
the invoice, its lines, and every extracted field with its confidence. The
confidence gate (D-12) decides whether the invoice is ready for the rule engine
or must go to a human first. No approval decision is made here — that is the
rule engine's job in the next stage.
"""
from __future__ import annotations

import datetime
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.config import settings
from app.extraction.capture import capture_text
from app.extraction.factory import get_extractor
from app.models.operational import (
    ExtractedField, Invoice, InvoiceLine, InvoiceStatusHistory,
)
from app.models.reference import PurchaseOrder, Vendor

# Values that mean "no PO", however the document prints the blank.
_NO_PO = {"", "-", "—", "–", "n/a", "na", "none"}
# Statuses in which an invoice number is still "live" and blocks a duplicate.
_ACTIVE = ("denied", "voided", "returned_to_vendor")


@dataclass
class ProcessResult:
    outcome: str            # the invoice status, or "duplicate" / "extraction_failed"
    invoice_id: int | None
    message: str


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def to_cents(value: str | None) -> int | None:
    """'$18,450.00' or '18,450.00' -> 1845000. Blank or unparseable -> None."""
    if not value:
        return None
    cleaned = value.replace("$", "").replace(",", "").strip()
    try:
        return int((Decimal(cleaned) * 100).to_integral_value())
    except (InvalidOperation, ValueError):
        return None


def to_quantity(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return float(value.replace(",", "").strip())
    except ValueError:
        return None


def normalize_po(value: str | None) -> str | None:
    if not value or value.strip().lower() in _NO_PO:
        return None
    return value.strip()


def classify(confidence: float) -> str:
    """Map a confidence to the gate band (D-12)."""
    if confidence >= settings.confidence_auto_accept:
        return "accepted"
    if confidence >= settings.confidence_floor:
        return "flagged"
    return "required"


def _group_lines(fields) -> dict[int, dict[str, str]]:
    """Collect line[N].key fields back into {N: {key: value}}."""
    grouped: dict[int, dict[str, str]] = {}
    pattern = re.compile(r"^line\[(\d+)\]\.(\w+)$")
    for field in fields:
        match = pattern.match(field.field_name)
        if match:
            number = int(match.group(1))
            grouped.setdefault(number, {})[match.group(2)] = field.value
    return grouped


def _header(fields) -> dict[str, object]:
    return {f.field_name: f for f in fields if not f.field_name.startswith("line[")}


def process_pdf(pdf_path: str | Path, session) -> ProcessResult:
    """Process one PDF within an existing session. Commits on success."""
    path = Path(pdf_path)

    # 1. Text capture. A file with no readable text at all fails here.
    try:
        capture = capture_text(path)
    except (FileNotFoundError, ValueError) as exc:
        return ProcessResult("extraction_failed", None, str(exc))

    # 2. Extraction via the configured provider (stub by default).
    fields = get_extractor().extract(capture.text)
    header = _header(fields)

    def value_of(name: str) -> str:
        field = header.get(name)
        return field.value if field else ""

    # 3. Resolve vendor by exact name; unmatched -> None (VEN-01 handles it later).
    vendor = None
    if value_of("vendor_name"):
        vendor = session.query(Vendor).filter(Vendor.name == value_of("vendor_name")).first()

    invoice_number = value_of("invoice_number")

    # 4. Duplicate check (DUP-01, at intake). An existing live invoice with the
    #    same vendor and number means this document is a resubmission: record it
    #    against the original and do not create a competing row.
    if vendor and invoice_number:
        existing = (
            session.query(Invoice)
            .filter(
                Invoice.vendor_id == vendor.id,
                Invoice.invoice_number == invoice_number,
                Invoice.status.notin_(_ACTIVE),
            )
            .first()
        )
        if existing:
            session.add(InvoiceStatusHistory(
                invoice_id=existing.id, from_status=existing.status,
                to_status=existing.status, actor_id=None, rule_code="DUP-01",
                reason=f"Duplicate submission rejected: {path.name}", occurred_at=_now(),
            ))
            session.commit()
            return ProcessResult("duplicate", existing.id,
                                 f"Duplicate of invoice {existing.id}")

    # 5. Resolve PO (a missing or unmatched PO is left empty; MAT-01 handles it).
    purchase_order = None
    po_number = normalize_po(value_of("po_number"))
    if po_number:
        purchase_order = (
            session.query(PurchaseOrder)
            .filter(PurchaseOrder.po_number == po_number)
            .first()
        )

    # 6. Create the invoice in 'received', then record intake.
    provider = (settings.llm_provider or "stub").strip().lower()
    value_source = "llm" if provider != "stub" else capture.source

    invoice = Invoice(
        vendor_id=vendor.id if vendor else None,
        purchase_order_id=purchase_order.id if purchase_order else None,
        invoice_number=invoice_number or "(unreadable)",
        invoice_date=value_of("invoice_date") or None,
        currency=value_of("currency") or "USD",
        subtotal_cents=to_cents(value_of("subtotal")),
        freight_cents=to_cents(value_of("freight")),
        tax_cents=to_cents(value_of("tax")),
        total_cents=to_cents(value_of("total")),
        payment_terms=value_of("payment_terms") or None,
        notes_raw=value_of("notes") or None,
        status="received",
        source_file=str(path),
        received_at=_now(),
        created_by=None,
    )
    session.add(invoice)
    session.flush()
    session.add(InvoiceStatusHistory(
        invoice_id=invoice.id, from_status=None, to_status="received",
        actor_id=None, reason="Intake", occurred_at=_now(),
    ))

    # 7. Line items.
    for number, line in _group_lines(fields).items():
        session.add(InvoiceLine(
            invoice_id=invoice.id, line_number=number,
            sku=line.get("sku") or None, description=line.get("description") or None,
            quantity=to_quantity(line.get("quantity")),
            unit_price_cents=to_cents(line.get("unit_price")),
            line_total_cents=to_cents(line.get("line_total")),
        ))

    # 8. Every extracted field, with its confidence and evidence.
    for field in fields:
        session.add(ExtractedField(
            invoice_id=invoice.id, field_name=field.field_name, value_raw=field.value,
            confidence=field.confidence, source=value_source,
            source_text=field.source_text or None,
        ))

    # 9. Confidence gate: any field below the accept line means a human looks
    #    first; otherwise the invoice is ready for evaluation.
    needs_review = any(f.confidence < settings.confidence_auto_accept for f in fields)
    new_status = "needs_review" if needs_review else "evaluating"
    invoice.status = new_status
    session.add(InvoiceStatusHistory(
        invoice_id=invoice.id, from_status="received", to_status=new_status,
        actor_id=None, reason="Extraction complete", occurred_at=_now(),
    ))

    session.commit()
    return ProcessResult(new_status, invoice.id, "processed")