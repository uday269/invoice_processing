"""VAR rules — stage 6: price and total variance.

The match confirmed the paperwork; variance asks whether the numbers honour the
agreement. Unit prices are compared against the contract (then the PO): under 2%
passes, 2-5% is reviewed, over 5% is denied. The invoice total is checked both
ways against the PO total, freight against the agreed cap, and any credit memo
is surfaced. Each invoice is fully matched so evaluation reaches this stage.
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


# --- VAR-01 within tolerance ----------------------------------------------

def test_unit_price_within_tolerance_passes(db_session):
    # Billed at the contract price exactly: zero variance.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-VAR01",
        vendor_code="V-1001", po_number="PO-8801", total_cents=73800,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "VAR-01") == "pass"


# --- VAR-02 moderate variance ---------------------------------------------

def test_unit_price_moderate_variance_manual_review(db_session):
    # 12669 is 3% above the 12300 contract price — inside the 2-5% band.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-VAR02",
        vendor_code="V-1001", po_number="PO-8801", total_cents=76014,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12669,
                "line_total_cents": 76014}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAR-02"


# --- VAR-03 high variance (mirrors INV-2611) ------------------------------

def test_unit_price_high_variance_denied(db_session):
    # 8424 is 8% above the 7800 contract price — over the 5% ceiling.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2611",
        vendor_code="V-1005", po_number="PO-8807", total_cents=438048,
        lines=[{"sku": "AXE-STD", "quantity": 52, "unit_price_cents": 8424,
                "line_total_cents": 438048}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "VAR-03"


# --- VAR-04 total over PO --------------------------------------------------

def test_total_over_po_denied(db_session):
    # Unit price matches, quantity matches, but freight pushes the total well
    # above the PO total (freight, not quantity, so MAT-05 stays clear).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-VAR04",
        vendor_code="V-1001", po_number="PO-8801", total_cents=90000,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "VAR-04"


# --- VAR-05 freight over the agreed cap -----------------------------------

def test_freight_over_cap_manual_review(db_session):
    # Mountain Trail's contract caps freight at $150; this invoice bills $200.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-VAR05",
        vendor_code="V-1003", po_number="PO-8813",
        subtotal_cents=800000, freight_cents=20000, tax_cents=0,
        lines=[
            {"sku": "SNW-25", "quantity": 80, "unit_price_cents": 8900,
             "line_total_cents": 712000},
            {"sku": "TRK-2", "quantity": 16, "unit_price_cents": 5500,
             "line_total_cents": 88000},
        ],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAR-05"


# --- VAR-06 credit memo ----------------------------------------------------

def test_credit_memo_in_notes_manual_review(db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-VAR06",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
        notes_raw="Credit memo applied for a prior overcharge.",
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAR-06"


# --- VAR-07 total under PO -------------------------------------------------

def test_total_under_po_manual_review(db_session):
    # 70000 is ~10% below the 78000 PO total — a short-bill worth a human's eyes.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-VAR07",
        vendor_code="V-1001", po_number="PO-8801", total_cents=70000,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "VAR-07"