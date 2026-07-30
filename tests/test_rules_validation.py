"""VAL rules — stage 1: completeness, reconciliation, date, currency, age.

These are the first gate. A missing core field goes back to the vendor; amounts
that don't add up, a future date, or a non-USD currency need a human; an invoice
submitted long after the goods arrived is denied. Each test builds one invoice
that isolates a single condition, so a failure names exactly which rule drifted.
"""
from app.models.operational import RuleEvaluation
from app.rules.engine import evaluate_invoice
from tests.factories import firing_rule, make_evaluating_invoice


def _rule_result(session, invoice, code):
    """The recorded pass/fail/not_applicable for one rule on one invoice."""
    row = (
        session.query(RuleEvaluation)
        .filter_by(invoice_id=invoice.id, rule_code=code)
        .order_by(RuleEvaluation.id.desc())
        .first()
    )
    return row.result if row else None


# --- VAL-01 completeness --------------------------------------------------

def test_complete_invoice_passes_val01(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-COMPLETE",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
        invoice_date="2026-07-16",
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "VAL-01") == "pass"


def test_missing_required_field_returned_to_vendor(db_session):
    # Invoice date absent — VAL-01 sends it back rather than guessing.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-NODATE",
        vendor_code="V-1004", total_cents=330000,
        invoice_date=None, received_at="2026-07-20T12:00:00+00:00",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "returned_to_vendor"
    assert firing_rule(db_session, invoice) == "VAL-01"


def test_multiple_missing_fields_are_all_listed(db_session):
    # Date and total both absent — the return notice must name every one.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-BARE",
        vendor_code="V-1004", total_cents=None,
        invoice_date=None, received_at="2026-07-20T12:00:00+00:00",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "returned_to_vendor"
    row = (
        db_session.query(RuleEvaluation)
        .filter_by(invoice_id=invoice.id, rule_code="VAL-01")
        .first()
    )
    assert "invoice date" in row.detail
    assert "total" in row.detail


# --- VAL-02 reconciliation ------------------------------------------------

def test_amounts_reconcile_val02_passes(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-RECON",
        vendor_code="V-1001", po_number="PO-8801",
        subtotal_cents=70000, freight_cents=5000, tax_cents=3000,  # total 78000
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "VAL-02") == "pass"


def test_amounts_do_not_reconcile_manual_review(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-BADMATH",
        vendor_code="V-1001", po_number="PO-8801",
        subtotal_cents=70000, freight_cents=5000, tax_cents=3000,
        total_cents=90000,  # stated total does not match the parts
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAL-02"


# --- VAL-03 future date ---------------------------------------------------

def test_future_invoice_date_manual_review(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-FUTURE",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
        invoice_date="2026-08-20", received_at="2026-07-20T12:00:00+00:00",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAL-03"


# --- VAL-04 currency (mirrors INV-2610) -----------------------------------

def test_non_usd_currency_manual_review(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2610",
        vendor_code="V-1006", po_number="PO-8814", total_cents=590000,
        currency="CAD", invoice_date="2026-07-16",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAL-04"


# --- VAL-05 age -----------------------------------------------------------

def test_invoice_older_than_180_days_denied(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-STALE",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
        invoice_date="2027-01-20", received_at="2027-02-01T12:00:00+00:00",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "VAL-05"