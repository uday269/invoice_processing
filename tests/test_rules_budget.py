"""BUD rule — stage 7: department budget availability.

An otherwise-clean invoice can only be approved if its department still has the
money. BUD-01 compares the invoice total against remaining budget (budgeted
minus already committed); if it doesn't fit, the invoice waits for a budget
decision rather than being approved. Operations is seeded near-exhausted to arm
the failing case; Merchandising has ample headroom for the passing case.
"""
from app.models.reference import Budget, Department
from app.rules.engine import evaluate_invoice
from tests.factories import firing_rule, make_evaluating_invoice

# The two freight lines that make up PO-8812 ($9,500 against Operations).
_FREIGHT_LINES = [
    {"sku": "FRT-LTL", "quantity": 1, "unit_price_cents": 900000,
     "line_total_cents": 900000},
    {"sku": "FRT-FUEL", "quantity": 1, "unit_price_cents": 40000,
     "line_total_cents": 40000},
]


def _rule_result(session, invoice, code):
    from app.models.operational import RuleEvaluation
    row = (
        session.query(RuleEvaluation)
        .filter_by(invoice_id=invoice.id, rule_code=code)
        .order_by(RuleEvaluation.id.desc())
        .first()
    )
    return row.result if row else None


def _ops_budget(session):
    dept = session.query(Department).filter_by(code="OPS").one()
    return session.query(Budget).filter_by(department_id=dept.id, fiscal_year=2026).one()


# --- BUD-01 over budget ----------------------------------------------------

def test_invoice_over_remaining_budget_pending_approval(db_session):
    # $9,500 against Operations, which has only $5,000 left (INV-2616).
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-2616",
        vendor_code="V-1008", po_number="PO-8812", total_cents=950000,
        lines=_FREIGHT_LINES,
    )
    outcome = evaluate_invoice(db_session, invoice)
    assert outcome == "pending_budget"
    assert firing_rule(db_session, invoice) == "BUD-01"


# --- BUD-01 within budget --------------------------------------------------

def test_invoice_within_budget_passes(db_session):
    # A Merchandising invoice matching its PO total, against a department with
    # plenty of headroom. Total matches PO-8801 so VAR-04/07 stay clear and
    # evaluation reaches the budget stage.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-BUD-OK",
        vendor_code="V-1001", po_number="PO-8801", total_cents=78000,
        lines=[{"sku": "TNT-4P", "quantity": 6, "unit_price_cents": 12300,
                "line_total_cents": 73800}],
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "BUD-01") == "pass"


# --- BUD-01 boundary: exactly at the limit --------------------------------

def test_invoice_exactly_at_budget_limit_passes(db_session):
    # Remaining budget set to exactly the invoice total: equal is not "over".
    budget = _ops_budget(db_session)
    budget.amount_committed_cents = budget.amount_budgeted_cents - 950000
    db_session.commit()
    invoice = make_evaluating_invoice(
        db_session, invoice_number="INV-BUD-EDGE",
        vendor_code="V-1008", po_number="PO-8812", total_cents=950000,
        lines=_FREIGHT_LINES,
    )
    evaluate_invoice(db_session, invoice)
    assert _rule_result(db_session, invoice, "BUD-01") == "pass"