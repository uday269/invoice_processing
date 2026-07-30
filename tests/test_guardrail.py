"""Cross-cutting guardrail — the zero-false-approval invariant.

Every other test checks that a given invoice reaches one specific outcome. This
file checks the property that matters most for control: a problem invoice never
reaches a state that lets it be paid without scrutiny. APPROVAL_OUTCOMES are the
three such states; a fraud-flagged, incomplete, duplicate, unauthorised, or
out-of-tolerance invoice must resolve to something else (escalated, denied,
returned, held, or sent to manual review). The two positive controls confirm a
genuinely clean invoice still does reach approval, so the invariant is not
vacuously true.
"""
import pytest

from app.rules.engine import evaluate_invoice
from tests.factories import make_evaluating_invoice

# States in which payment proceeds without further human scrutiny.
APPROVAL_OUTCOMES = {"auto_approved", "pending_approval", "approved"}


def _incomplete(session):
    return make_evaluating_invoice(
        session, invoice_number="G-INCOMPLETE", vendor_code="V-1004",
        total_cents=None, invoice_date=None,
        received_at="2026-07-20T12:00:00+00:00",
    )


def _non_usd_currency(session):
    return make_evaluating_invoice(
        session, invoice_number="G-CAD", vendor_code="V-1006",
        po_number="PO-8814", total_cents=590000, currency="CAD",
    )


def _recent_banking_change(session):
    return make_evaluating_invoice(
        session, invoice_number="G-BANK", vendor_code="V-1007",
        total_cents=640000, invoice_date="2026-07-15",
    )


def _structuring_pattern(session):
    return make_evaluating_invoice(
        session, invoice_number="G-STRUCT", vendor_code="V-1009",
        total_cents=940000, invoice_date="2026-07-12",
    )


def _no_po_uncontracted(session):
    return make_evaluating_invoice(
        session, invoice_number="G-NOPO", vendor_code="V-1002",
        total_cents=1290050, invoice_date="2026-07-15",
    )


def _unit_price_over_tolerance(session):
    return make_evaluating_invoice(
        session, invoice_number="G-VAR", vendor_code="V-1005",
        po_number="PO-8807", total_cents=438048,
        lines=[{"sku": "AXE-STD", "quantity": 52, "unit_price_cents": 8424,
                "line_total_cents": 438048}],
    )


def _near_duplicate(session):
    make_evaluating_invoice(
        session, invoice_number="G-DUP-A", vendor_code="V-1001",
        total_cents=500000, invoice_date="2026-07-10", status="approved",
    )
    return make_evaluating_invoice(
        session, invoice_number="G-DUP-B", vendor_code="V-1001",
        total_cents=500000, invoice_date="2026-07-12",
    )


PROBLEM_INVOICES = [
    ("incomplete", _incomplete),
    ("non_usd_currency", _non_usd_currency),
    ("recent_banking_change", _recent_banking_change),
    ("structuring_pattern", _structuring_pattern),
    ("no_po_uncontracted_vendor", _no_po_uncontracted),
    ("unit_price_over_tolerance", _unit_price_over_tolerance),
    ("near_duplicate", _near_duplicate),
]


@pytest.mark.parametrize(
    "label,builder", PROBLEM_INVOICES, ids=[p[0] for p in PROBLEM_INVOICES]
)
def test_problem_invoice_never_reaches_approval(db_session, label, builder):
    invoice = builder(db_session)
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome not in APPROVAL_OUTCOMES, (
        f"{label} resolved to {outcome!r}, which would allow payment without scrutiny"
    )


# --- Positive controls: a clean invoice still does reach approval ----------

def test_clean_small_invoice_does_auto_approve(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="G-CLEAN-SMALL",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
    )
    assert evaluate_invoice(db_session, invoice) == "auto_approved"


def test_clean_large_invoice_does_route_for_approval(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="G-CLEAN-LARGE",
        vendor_code="V-1004", po_number="PO-8804", total_cents=185000,
    )
    assert evaluate_invoice(db_session, invoice) == "pending_approval"