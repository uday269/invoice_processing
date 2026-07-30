"""Human actions on an invoice — the service layer between people and the engine.

The rule engine decides where an invoice lands; this module is how a person acts
on that decision. Every action makes one guarded state change and writes an
append-only history row recording who acted, when, and why — the same
InvoiceStatusHistory the engine writes, but carrying an actor instead of a rule.
Callers (the web application, a script) go through these functions; nothing else
writes invoice.status directly, so the audit trail is always complete.
"""
from __future__ import annotations

import datetime

from app.models.operational import Invoice, InvoiceStatusHistory
from app.models.reference import AppUser, Budget, PurchaseOrder

# States a person decides with approve / reject / return.
DECISION_STATES = {"pending_approval", "pending_budget", "manual_review", "escalated"}
# States resolved by reworking the underlying data and re-evaluating.
REWORK_STATES = {"needs_review", "warehouse_check"}


class ActionError(Exception):
    """Raised when an action is not permitted for the invoice's state or the user.
    The web layer turns this into a message; it is never a silent failure."""


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def can_decide(actor: AppUser, invoice: Invoice) -> bool:
    """Whether a user may approve, reject, or return this invoice.

    The CFO may decide anything (the override authority, EXC-01). Everyone else
    needs an authority limit at least the invoice total — the same band ceilings
    the routing rules use, so a higher-band approver can act on a lower invoice.
    """
    if actor is None:
        return False
    if actor.role == "cfo":
        return True
    if invoice.total_cents is None:
        return False
    limit = actor.authority_limit_cents
    return limit is not None and limit >= invoice.total_cents


def _adjust_budget(session, invoice: Invoice, sign: int) -> None:
    """Add (sign +1) or release (sign -1) the invoice total against its budget."""
    if invoice.total_cents is None or invoice.purchase_order_id is None:
        return
    po = session.get(PurchaseOrder, invoice.purchase_order_id)
    if po is None or po.department_id is None:
        return
    fiscal_year = int(invoice.received_at[:4])
    budget = (
        session.query(Budget)
        .filter_by(department_id=po.department_id, fiscal_year=fiscal_year)
        .first()
    )
    if budget is not None:
        budget.amount_committed_cents += sign * invoice.total_cents


def _transition(session, invoice, to_status, actor, reason=None, acting_for=None):
    frm = invoice.status
    invoice.status = to_status
    invoice.assigned_to = None  # the decision state is left; the engine reassigns if it returns

    # Keep the budget consistent: commit on the way into an approved state,
    # release if an approval is later reversed.
    committed = frm in ("approved", "auto_approved")
    approved_now = to_status in ("approved", "auto_approved")
    if approved_now and not committed:
        _adjust_budget(session, invoice, +1)
    elif committed and not approved_now:
        _adjust_budget(session, invoice, -1)

    session.add(InvoiceStatusHistory(
        invoice_id=invoice.id, from_status=frm, to_status=to_status,
        actor_id=actor.id if actor else None,
        acting_for_id=acting_for.id if acting_for else None,
        reason=reason, rule_code=None, occurred_at=_now(),
    ))
    session.commit()
    return to_status


def approve(session, invoice, actor, acting_for=None) -> str:
    if invoice.status not in DECISION_STATES:
        raise ActionError(f"An invoice in '{invoice.status}' cannot be approved.")
    if not can_decide(actor, invoice):
        raise ActionError("This user's authority limit does not cover this invoice.")
    return _transition(session, invoice, "approved", actor, acting_for=acting_for)


def reject(session, invoice, actor, reason, acting_for=None) -> str:
    if invoice.status not in DECISION_STATES:
        raise ActionError(f"An invoice in '{invoice.status}' cannot be rejected.")
    if not can_decide(actor, invoice):
        raise ActionError("This user's authority limit does not cover this invoice.")
    if not (reason and reason.strip()):
        raise ActionError("A reason is required to reject an invoice.")
    return _transition(session, invoice, "denied", actor, reason=reason, acting_for=acting_for)


def return_to_vendor(session, invoice, actor, reason, acting_for=None) -> str:
    if invoice.status not in DECISION_STATES:
        raise ActionError(f"An invoice in '{invoice.status}' cannot be returned.")
    if not can_decide(actor, invoice):
        raise ActionError("This user's authority limit does not cover this invoice.")
    if not (reason and reason.strip()):
        raise ActionError("A reason is required to return an invoice.")
    return _transition(session, invoice, "returned_to_vendor", actor,
                       reason=reason, acting_for=acting_for)


def send_for_reevaluation(session, invoice, actor) -> str:
    """Return a reworked invoice (corrected fields, confirmed receipt) to the engine."""
    if invoice.status not in REWORK_STATES:
        raise ActionError(f"An invoice in '{invoice.status}' is not awaiting rework.")
    if actor is None or not actor.is_active:
        raise ActionError("An active user is required.")
    return _transition(session, invoice, "evaluating", actor)


def void(session, invoice, actor, reason) -> str:
    """Close a record ingested in error, keeping it forever (UC-13)."""
    if actor is None or actor.role != "ap_manager":
        raise ActionError("Only an AP Manager may void an invoice.")
    if invoice.status in ("approved", "auto_approved"):
        raise ActionError("Approved invoices cannot be voided.")
    if invoice.status == "voided":
        raise ActionError("This invoice is already voided.")
    if not (reason and reason.strip()):
        raise ActionError("A reason is required to void an invoice.")
    return _transition(session, invoice, "voided", actor, reason=reason)


def override(session, invoice, actor, decision, reason) -> str:
    """CFO override of a decision (EXC-01)."""
    if actor is None or actor.role != "cfo":
        raise ActionError("Only the CFO may override a decision.")
    if decision not in ("approved", "denied"):
        raise ActionError("An override must be either approved or denied.")
    if invoice.status == "voided":
        raise ActionError("A voided invoice cannot be overridden.")
    if not (reason and reason.strip()):
        raise ActionError("A reason is required for an override.")
    return _transition(session, invoice, decision, actor, reason=reason)