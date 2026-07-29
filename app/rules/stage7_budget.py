"""Stage 7 — budget (BUD rule).

Before an otherwise-clean invoice can be approved, the department has to have
the money. If the remaining budget (budgeted minus already committed) cannot
cover the invoice, it waits for a budget decision rather than being approved.
The commitment itself is recorded by the engine when the invoice is approved,
not here — this rule only checks availability.
"""
from __future__ import annotations

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed


def bud_01_budget(ctx: RuleContext) -> RuleResult:
    budget = ctx.budget
    total = ctx.invoice.total_cents
    if budget is None or total is None:
        return not_applicable("BUD-01", "No department budget to check")
    available = budget.amount_budgeted_cents - budget.amount_committed_cents
    if total > available:
        return fired("BUD-01", "pending_budget",
                     f"Invoice ${total / 100:,.2f} exceeds the department's remaining "
                     f"budget ${available / 100:,.2f}")
    return passed("BUD-01", f"Within budget (${available / 100:,.2f} available)")


RULES = [
    bud_01_budget,
]