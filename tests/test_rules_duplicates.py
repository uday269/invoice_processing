"""DUP rules — stage 2: catching the same invoice billed twice.

DUP-01 (exact vendor + number) is really enforced by the database's unique
constraint and by intake rejection; in the engine it is defence-in-depth, so the
test that matters pins down the constraint itself. DUP-02 catches the subtler
case — same vendor and total within seven days under a different number — and is
exercised directly through the engine.
"""
import pytest
from sqlalchemy.exc import IntegrityError

from app.models.operational import RuleEvaluation
from app.rules.engine import evaluate_invoice
from tests.factories import firing_rule, make_evaluating_invoice


def _rule_result(session, invoice, code):
    row = (
        session.query(RuleEvaluation)
        .filter_by(invoice_id=invoice.id, rule_code=code)
        .order_by(RuleEvaluation.id.desc())
        .first()
    )
    return row.result if row else None


# --- DUP-01 exact duplicate (the database is the real guard) --------------

def test_exact_duplicate_rejected_by_database(db_session):
    # First invoice lands normally.
    make_evaluating_invoice(
        db_session, invoice_number="DUP-SAME",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
    )
    # The same vendor and number cannot become a second row — this is what
    # stops an invoice being paid twice (TC-57, TC-60).
    with pytest.raises(IntegrityError):
        make_evaluating_invoice(
            db_session, invoice_number="DUP-SAME",
            vendor_code="V-1001", total_cents=78000,
        )
    db_session.rollback()


def test_same_number_different_vendor_is_not_a_duplicate(db_session):
    # A prior invoice for Alpine Peak.
    make_evaluating_invoice(
        db_session, invoice_number="SHARED-9",
        vendor_code="V-1001", total_cents=120000, status="approved",
    )
    # Mountain Trail reusing that number is not a duplicate (TC-58).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="SHARED-9",
        vendor_code="V-1003", total_cents=120000,
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "DUP-01") == "pass"


# --- DUP-02 near duplicate -------------------------------------------------

def test_near_duplicate_flagged_for_review(db_session):
    # Same vendor and total two days apart, different number (TC-59).
    make_evaluating_invoice(
        db_session, invoice_number="AP-100",
        vendor_code="V-1001", total_cents=500000,
        invoice_date="2026-07-10", status="approved",
    )
    invoice = make_evaluating_invoice(
        db_session, invoice_number="AP-200",
        vendor_code="V-1001", total_cents=500000,
        invoice_date="2026-07-12",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "DUP-02"


def test_same_total_outside_window_is_not_flagged(db_session):
    # Same vendor and total, but fourteen days apart — DUP-02 must not fire.
    make_evaluating_invoice(
        db_session, invoice_number="AP-300",
        vendor_code="V-1001", total_cents=500000,
        invoice_date="2026-07-01", status="approved",
    )
    invoice = make_evaluating_invoice(
        db_session, invoice_number="AP-400",
        vendor_code="V-1001", total_cents=500000,
        invoice_date="2026-07-15",
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "DUP-02") == "pass"