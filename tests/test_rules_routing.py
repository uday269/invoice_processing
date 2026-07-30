"""AUTO and APR rules — stages 8 and 9: auto-approval and band routing.

A clean, fully matched invoice under $1,000 clears without a human (AUTO-01).
Larger invoices route to an approver by dollar band, and the engine assigns a
person in that role. Each invoice matches its PO total so it survives variance
and reaches routing; the two whose totals are round get a line item so the
round-number fraud check (FRD-04) stays clear.
"""
from app.models.reference import AppUser, PurchaseOrder
from app.rules.engine import evaluate_invoice
from tests.factories import firing_rule, make_evaluating_invoice


def _approver_role(session, invoice):
    if invoice.assigned_to is None:
        return None
    user = session.get(AppUser, invoice.assigned_to)
    return user.role if user else None


# --- AUTO-01 auto-approval -------------------------------------------------

def test_small_clean_invoice_auto_approved(db_session):
    # $780, fully matched, under the $1,000 ceiling (INV-2601).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2601",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "auto_approved"
    assert firing_rule(db_session, invoice) == "AUTO-01"


def test_at_auto_approve_limit_routes_to_human(db_session):
    # Exactly $1,000 is not "under" $1,000, so it routes instead of clearing.
    # The PO total is set to match so variance stays clear at the boundary.
    po = db_session.query(PurchaseOrder).filter_by(po_number="PO-8801").one()
    po.total_cents = 100000
    db_session.commit()
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-LIMIT",
        vendor_code="V-1001", po_number="PO-8801", total_cents=100000,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_approval"
    assert firing_rule(db_session, invoice) == "APR-01"


# --- APR bands -------------------------------------------------------------

def test_band_1_routes_to_purchasing_supervisor(db_session):
    # $1,850 (INV-2602).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2602",
        vendor_code="V-1004", po_number="PO-8804", total_cents=185000,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_approval"
    assert firing_rule(db_session, invoice) == "APR-01"
    assert _approver_role(db_session, invoice) == "purchasing_supervisor"


def test_band_2_routes_to_department_manager(db_session):
    # $8,250 (INV-2603).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2603",
        vendor_code="V-1003", po_number="PO-8803", total_cents=825000,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_approval"
    assert firing_rule(db_session, invoice) == "APR-02"
    assert _approver_role(db_session, invoice) == "department_manager"


def test_band_3_routes_to_operations_director(db_session):
    # $18,450 (INV-2604).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2604",
        vendor_code="V-1001", po_number="PO-8802", total_cents=1845000,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_approval"
    assert firing_rule(db_session, invoice) == "APR-03"
    assert _approver_role(db_session, invoice) == "operations_director"


def test_band_4_routes_to_finance_director(db_session):
    # $72,000 (INV-2605); round total, so a line item keeps FRD-04 clear.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2605",
        vendor_code="V-1005", po_number="PO-8805", total_cents=7200000,
        lines=[{"sku": "AXE-STD", "quantity": 800, "unit_price_cents": 7800,
                "line_total_cents": 6240000}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_approval"
    assert firing_rule(db_session, invoice) == "APR-04"
    assert _approver_role(db_session, invoice) == "finance_director"


def test_band_5_routes_to_cfo(db_session):
    # $128,000 (INV-2606); round total, so a line item keeps FRD-04 clear.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2606",
        vendor_code="V-1006", po_number="PO-8806", total_cents=12800000,
        lines=[{"sku": "SKI-AL", "quantity": 400, "unit_price_cents": 31000,
                "line_total_cents": 12400000}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_approval"
    assert firing_rule(db_session, invoice) == "APR-05"
    assert _approver_role(db_session, invoice) == "cfo"