"""The rule engine — runs one invoice through the nine stages.

Stages run in order (completeness, duplicates, fraud, vendor, match, variance,
budget, auto-approval, routing). Within a stage, rules run in order. Every rule
is recorded in rule_evaluation, pass or fail, so the decision is fully auditable.
The first rule that fires with a blocking outcome sets the invoice's status and
evaluation stops there — this is what makes each invoice resolve to exactly one
reason. On approval the department budget is committed; on routing the approver
is assigned from the same band table the routing rules use.
"""
from __future__ import annotations

import datetime

from app.models.operational import Invoice, InvoiceStatusHistory, RuleEvaluation
from app.models.reference import AppUser
from app.rules import (
    stage1_completeness, stage2_duplicates, stage3_fraud, stage4_vendor,
    stage5_match, stage6_variance, stage7_budget, stage8_auto_approval,
    stage9_routing,
)
from app.rules.context import RuleContext
from app.rules.stage9_routing import band_for

STAGES = [
    stage1_completeness, stage2_duplicates, stage3_fraud, stage4_vendor,
    stage5_match, stage6_variance, stage7_budget, stage8_auto_approval,
    stage9_routing,
]

# Outcomes that commit the department budget when reached.
APPROVED_OUTCOMES = {"auto_approved", "approved"}


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _find_approver(session, role: str, department_id):
    """Pick an active user for a role, preferring the invoice's own department."""
    users = (
        session.query(AppUser)
        .filter(AppUser.role == role, AppUser.is_active == 1)
        .all()
    )
    if not users:
        return None
    if department_id is not None:
        for user in users:
            if user.department_id == department_id:
                return user
    return users[0]


def evaluate_invoice(session, invoice: Invoice) -> str:
    """Evaluate one invoice, persist the trail and outcome, and return the status."""
    ctx = RuleContext(session, invoice)

    final_outcome = None
    firing_code = None
    firing_detail = ""

    for stage in STAGES:
        for rule in stage.RULES:
            result = rule(ctx)
            session.add(RuleEvaluation(
                invoice_id=invoice.id, rule_code=result.code, result=result.result,
                detail=result.detail, evaluated_at=_now(),
            ))
            if result.is_blocking:
                final_outcome = result.outcome
                firing_code = result.code
                firing_detail = result.detail
                break
        if final_outcome is not None:
            break

    # Defensive: a clean invoice always resolves at auto-approval or routing, but
    # if nothing blocked, hold it for a human rather than leaving it evaluating.
    if final_outcome is None:
        final_outcome = "manual_review"
        firing_detail = "No rule produced a decision"

    previous = invoice.status
    invoice.status = final_outcome

    # Route: assign the approver from the same band boundaries the rules used.
    if final_outcome == "pending_approval" and invoice.total_cents is not None:
        band = band_for(invoice.total_cents)
        if band:
            role = band[0]
            department_id = ctx.purchase_order.department_id if ctx.purchase_order else None
            approver = _find_approver(session, role, department_id)
            if approver:
                invoice.assigned_to = approver.id

    # Commit the budget only on an actual approval.
    if final_outcome in APPROVED_OUTCOMES and ctx.budget and invoice.total_cents:
        ctx.budget.amount_committed_cents += invoice.total_cents

    session.add(InvoiceStatusHistory(
        invoice_id=invoice.id, from_status=previous, to_status=final_outcome,
        actor_id=None, rule_code=firing_code, reason=firing_detail, occurred_at=_now(),
    ))
    session.commit()
    return final_outcome


def evaluate_all(session) -> list[tuple[Invoice, str]]:
    """Evaluate every invoice currently waiting in 'evaluating'."""
    invoices = (
        session.query(Invoice)
        .filter(Invoice.status == "evaluating")
        .order_by(Invoice.id)
        .all()
    )
    return [(invoice, evaluate_invoice(session, invoice)) for invoice in invoices]