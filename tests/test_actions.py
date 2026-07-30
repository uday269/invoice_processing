"""Human actions on invoices (B4) — authority, guards, audit, and budget.

Invoices are built directly in the state each action expects, then acted on by a
seeded user. The tests check that an action is refused unless the state allows it,
the user is authorised, and any required reason is present; that every action
leaves an audit row naming the actor; and that the department budget is committed
on approval and released if an approval is reversed.
"""
import pytest

from app.models.operational import InvoiceStatusHistory
from app.models.reference import AppUser, Budget, Department
from app.services.actions import (
    ActionError, approve, override, reject, return_to_vendor,
    send_for_reevaluation, void,
)
from tests.factories import make_evaluating_invoice


def _user(session, username):
    return session.query(AppUser).filter_by(username=username).one()


def _merch_budget(session):
    dept = session.query(Department).filter_by(code="MERCH").one()
    return session.query(Budget).filter_by(department_id=dept.id, fiscal_year=2026).one()


def _latest_history(session, invoice):
    return (
        session.query(InvoiceStatusHistory)
        .filter_by(invoice_id=invoice.id)
        .order_by(InvoiceStatusHistory.id.desc())
        .first()
    )


def _invoice(session, number, status, total, po="PO-8801", vendor="V-1001"):
    return make_evaluating_invoice(
        session, invoice_number=number, vendor_code=vendor,
        po_number=po, total_cents=total, status=status,
    )


# --- approve ---------------------------------------------------------------

def test_approve_moves_to_approved_and_records_actor(db_session):
    invoice = _invoice(db_session, "ACT-APR", "pending_approval", 800000)
    lortiz = _user(db_session, "lortiz")
    assert approve(db_session, invoice, lortiz) == "approved"
    assert invoice.status == "approved"
    row = _latest_history(db_session, invoice)
    assert row.from_status == "pending_approval"
    assert row.to_status == "approved"
    assert row.actor_id == lortiz.id


def test_approve_commits_the_department_budget(db_session):
    before = _merch_budget(db_session).amount_committed_cents
    invoice = _invoice(db_session, "ACT-BUD", "pending_approval", 800000)
    approve(db_session, invoice, _user(db_session, "lortiz"))
    assert _merch_budget(db_session).amount_committed_cents == before + 800000


def test_authority_limit_is_the_boundary(db_session):
    nfoss = _user(db_session, "nfoss")
    limit = nfoss.authority_limit_cents

    at_limit = _invoice(db_session, "ACT-AT", "pending_approval", limit)
    assert approve(db_session, at_limit, nfoss) == "approved"

    over_limit = _invoice(db_session, "ACT-OVER", "pending_approval", limit + 1)
    with pytest.raises(ActionError):
        approve(db_session, over_limit, nfoss)
    assert over_limit.status == "pending_approval"  # unchanged


def test_cfo_can_approve_any_amount(db_session):
    invoice = _invoice(db_session, "ACT-CFO", "pending_approval", 12800000)
    assert approve(db_session, invoice, _user(db_session, "glindberg")) == "approved"


def test_approve_refused_on_a_terminal_state(db_session):
    invoice = _invoice(db_session, "ACT-TERM", "approved", 500000)
    with pytest.raises(ActionError):
        approve(db_session, invoice, _user(db_session, "lortiz"))


def test_approve_records_delegation(db_session):
    invoice = _invoice(db_session, "ACT-DELG", "pending_approval", 500000)
    kvasquez = _user(db_session, "kvasquez")
    lortiz = _user(db_session, "lortiz")
    approve(db_session, invoice, kvasquez, acting_for=lortiz)
    assert _latest_history(db_session, invoice).acting_for_id == lortiz.id


# --- reject ----------------------------------------------------------------

def test_reject_requires_a_reason(db_session):
    invoice = _invoice(db_session, "ACT-NOREAS", "pending_approval", 500000)
    with pytest.raises(ActionError):
        reject(db_session, invoice, _user(db_session, "lortiz"), "   ")


def test_reject_denies_and_records_the_reason(db_session):
    invoice = _invoice(db_session, "ACT-REJ", "pending_approval", 500000)
    assert reject(db_session, invoice, _user(db_session, "lortiz"), "PO mismatch") == "denied"
    assert _latest_history(db_session, invoice).reason == "PO mismatch"


# --- return to vendor ------------------------------------------------------

def test_return_to_vendor_from_manual_review(db_session):
    invoice = _invoice(db_session, "ACT-RET", "manual_review", 500000)
    out = return_to_vendor(db_session, invoice, _user(db_session, "lortiz"),
                           "missing PO reference")
    assert out == "returned_to_vendor"


# --- rework ----------------------------------------------------------------

def test_rework_returns_to_evaluating(db_session):
    invoice = _invoice(db_session, "ACT-REWORK", "needs_review", 500000)
    assert send_for_reevaluation(db_session, invoice, _user(db_session, "praman")) == "evaluating"


def test_reevaluation_refused_from_a_decision_state(db_session):
    invoice = _invoice(db_session, "ACT-NOREWORK", "pending_approval", 500000)
    with pytest.raises(ActionError):
        send_for_reevaluation(db_session, invoice, _user(db_session, "praman"))


# --- void ------------------------------------------------------------------

def test_void_by_ap_manager(db_session):
    invoice = _invoice(db_session, "ACT-VOID", "manual_review", 500000)
    assert void(db_session, invoice, _user(db_session, "mellison"),
                "statement, not an invoice") == "voided"


def test_void_refused_on_approved(db_session):
    invoice = _invoice(db_session, "ACT-VOID-APR", "approved", 500000)
    with pytest.raises(ActionError):
        void(db_session, invoice, _user(db_session, "mellison"), "too late")


def test_void_requires_ap_manager(db_session):
    invoice = _invoice(db_session, "ACT-VOID-ROLE", "manual_review", 500000)
    with pytest.raises(ActionError):
        void(db_session, invoice, _user(db_session, "lortiz"), "not my call")


# --- override --------------------------------------------------------------

def test_override_requires_cfo(db_session):
    invoice = _invoice(db_session, "ACT-OVR-ROLE", "approved", 500000)
    with pytest.raises(ActionError):
        override(db_session, invoice, _user(db_session, "lortiz"), "denied", "no")


def test_override_reversal_releases_the_budget(db_session):
    before = _merch_budget(db_session).amount_committed_cents
    invoice = _invoice(db_session, "ACT-OVR", "pending_approval", 500000)

    approve(db_session, invoice, _user(db_session, "lortiz"))
    assert _merch_budget(db_session).amount_committed_cents == before + 500000

    override(db_session, invoice, _user(db_session, "glindberg"),
             "denied", "reversed after post-payment audit")
    assert invoice.status == "denied"
    assert _merch_budget(db_session).amount_committed_cents == before  # released