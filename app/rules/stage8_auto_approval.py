"""Stage 8 — auto-approval (AUTO rule).

By the time an invoice reaches this stage it has passed completeness, duplicate,
fraud, vendor, match, variance, and budget checks — so it is already clean and
fully matched, with unit variance under tolerance (anything higher would have
stopped at stage 6). The only remaining question is size: a small enough invoice
clears without a human. Everything larger goes on to routing for sign-off.
"""
from __future__ import annotations

from app.config import settings
from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable


def auto_01_auto_approve(ctx: RuleContext) -> RuleResult:
    total = ctx.invoice.total_cents
    limit = settings.auto_approve_limit_cents
    if total is None:
        return not_applicable("AUTO-01", "No total")

    fully_matched = ctx.purchase_order is not None and bool(ctx.receiving_reports)
    if total < limit and fully_matched:
        return fired("AUTO-01", "auto_approved",
                     f"Clean, fully matched invoice under ${limit / 100:,.0f}; auto-approved")
    if total >= limit:
        return not_applicable(
            "AUTO-01",
            f"Total ${total / 100:,.2f} at or above the ${limit / 100:,.0f} limit; routing for approval")
    return not_applicable("AUTO-01", "Not fully matched; routing for approval")


RULES = [
    auto_01_auto_approve,
]