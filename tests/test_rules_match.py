"""MAT rules — stage 5: the three-way match (PO, receiving report, invoice).

The core control. A missing PO is denied when the vendor has no contract and
returned when it does. An unapproved PO, a missing receiving report, or an
unauthorised item are denials; a partial or damaged receipt, or an invoiced
quantity beyond what was received, pull in a human. Tests reuse the seeded POs
and flip a single field where a scenario needs one.
"""
from app.models.reference import Department, PurchaseOrder, ReceivingReport, Vendor
from app.rules.engine import evaluate_invoice
from tests.factories import firing_rule, make_evaluating_invoice


# --- MAT-01 purchase order (both branches) --------------------------------

def test_no_po_uncontracted_vendor_denied(db_session):
    # Summit (V-1002) has no standing contract: a missing PO is unauthorised.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2607",
        vendor_code="V-1002", total_cents=1290050, invoice_date="2026-07-15",
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "MAT-01"


def test_no_po_contracted_vendor_returned(db_session):
    # Cascade (V-1004) is under an active contract: a missing PO is a
    # documentation gap, so the invoice is returned for the reference.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2615",
        vendor_code="V-1004", total_cents=330000, invoice_date="2026-07-15",
        lines=[{"sku": "ROP-60", "quantity": 22, "unit_price_cents": 15000,
                "line_total_cents": 330000}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "returned_to_vendor"
    assert firing_rule(db_session, invoice) == "MAT-01"


# --- MAT-02 unapproved PO --------------------------------------------------

def test_po_exists_but_not_approved_denied(db_session):
    po = db_session.query(PurchaseOrder).filter_by(po_number="PO-8801").one()
    po.is_approved = 0
    db_session.commit()
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-UNAPPROVED-PO",
        vendor_code="V-1001", po_number="PO-8801", total_cents=50037,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "MAT-02"


# --- MAT-03 no receiving report -------------------------------------------

def test_no_receiving_report_denied(db_session):
    vendor = db_session.query(Vendor).filter_by(vendor_code="V-1001").one()
    dept = db_session.query(Department).filter_by(code="MERCH").one()
    db_session.add(PurchaseOrder(
        po_number="PO-NORR", vendor_id=vendor.id, department_id=dept.id,
        issued_on="2026-07-01", total_cents=50000, is_approved=1,
    ))
    db_session.commit()
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-NORR",
        vendor_code="V-1001", po_number="PO-NORR", total_cents=50037,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "MAT-03"


# --- MAT-04 partial shipment ----------------------------------------------

def test_partial_shipment_manual_review(db_session):
    rr = db_session.query(ReceivingReport).filter_by(report_number="RR-8801").one()
    rr.is_partial = 1
    db_session.commit()
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-PARTIAL",
        vendor_code="V-1001", po_number="PO-8801", total_cents=73800,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "MAT-04"


# --- MAT-05 invoiced quantity exceeds received ----------------------------

def test_invoiced_quantity_exceeds_received_warehouse_check(db_session):
    # PO-8801 received 6 units; billing for 10 is a discrepancy for the warehouse.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-OVER",
        vendor_code="V-1001", po_number="PO-8801", total_cents=123000,
        lines=[{"sku": "TNT-4P", "quantity": 10, "unit_price_cents": 12300,
                "line_total_cents": 123000}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "warehouse_check"
    assert firing_rule(db_session, invoice) == "MAT-05"


# --- MAT-07 damaged goods --------------------------------------------------

def test_damaged_goods_manual_review(db_session):
    rr = db_session.query(ReceivingReport).filter_by(report_number="RR-8801").one()
    rr.has_damage = 1
    db_session.commit()
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-DAMAGE",
        vendor_code="V-1001", po_number="PO-8801", total_cents=73800,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "manual_review"
    assert firing_rule(db_session, invoice) == "MAT-07"


# --- MAT-08 unauthorised item ---------------------------------------------

def test_item_not_on_po_or_contract_denied(db_session):
    # A SKU absent from the PO and every contract. Quantity is left unset so the
    # over-received check (MAT-05) skips it and MAT-08 is the rule that fires.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-GHOST",
        vendor_code="V-1001", po_number="PO-8801", total_cents=5000,
        lines=[{"sku": "GHOST-9", "quantity": None, "unit_price_cents": 5000,
                "line_total_cents": 5000}],
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "denied"
    assert firing_rule(db_session, invoice) == "MAT-08"