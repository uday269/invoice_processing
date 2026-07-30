"""FRD rules — stage 3: fraud signals.

FRD-01 escalates when a vendor's bank details changed within 30 days of the
invoice's own date. FRD-03 escalates structuring — three or more invoices from
one vendor inside 30 days, each sized to 90-100% of an approval-band ceiling.
The seed arms both: Basecamp (V-1007) has a banking change dated 2026-07-10, and
Redrock (V-1009) already has two approved invoices in the $10,000 band, so one
more in-band invoice completes the pattern.
"""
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


# --- FRD-01 recent banking change -----------------------------------------

def test_recent_banking_change_escalated(db_session):
    # Basecamp changed bank details on 2026-07-10; this invoice is dated five
    # days later, inside the 30-day window (TC-61).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2612",
        vendor_code="V-1007", total_cents=640000, invoice_date="2026-07-15",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "escalated"
    assert firing_rule(db_session, invoice) == "FRD-01"


def test_old_banking_change_does_not_fire(db_session):
    # Same vendor, but this invoice is dated well outside the 30-day window,
    # so the change is no longer suspicious (TC-62).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-LATER",
        vendor_code="V-1007", total_cents=640000, invoice_date="2026-09-20",
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "FRD-01") == "pass"


# --- FRD-03 structuring ----------------------------------------------------

def test_structuring_pattern_escalated(db_session):
    # Third Redrock invoice in the $10,000 band within 30 days completes the
    # pattern with the two seeded ones (TC-65).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2613",
        vendor_code="V-1009", total_cents=940000, invoice_date="2026-07-12",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "escalated"
    assert firing_rule(db_session, invoice) == "FRD-03"


def test_structuring_boundary_at_band_floor_fires(db_session):
    # Exactly 90% of the $10,000 ceiling is inside the band — still a pattern.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-FLOOR",
        vendor_code="V-1009", total_cents=900000, invoice_date="2026-07-12",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "escalated"
    assert firing_rule(db_session, invoice) == "FRD-03"


def test_below_band_floor_is_not_structuring(db_session):
    # One dollar below the band floor: the third invoice no longer counts, so
    # only two in-band invoices remain — not a pattern (TC-66, TC-67).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-UNDER",
        vendor_code="V-1009", total_cents=899999, invoice_date="2026-07-12",
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "FRD-03") == "pass"
