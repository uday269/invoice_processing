"""Stage 9 — routing, terms, and override (APR, PAY, EXC rules).

Anything that reaches here is clean but too large to auto-approve, so it needs a
person's sign-off. The APR band rules route it to the right approver by dollar
amount; the PAY rules record the payment terms (they do not stop the pipeline);
the time-based APR rules and the CFO override act during the approval workflow,
not at this first evaluation, so here they simply do not apply.

band_for() is the single source of the band boundaries, used both by the APR
rules below and by the engine when it assigns the approver.
"""
from __future__ import annotations

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed

# low_cents, high_cents (None = no ceiling), approver role, code, label.
BANDS = [
    (0, 249999, "purchasing_supervisor", "APR-01", "up to $2,499.99"),
    (250000, 1000000, "department_manager", "APR-02", "$2,500.00 to $10,000.00"),
    (1000001, 5000000, "operations_director", "APR-03", "$10,000.01 to $50,000.00"),
    (5000001, 10000000, "finance_director", "APR-04", "$50,000.01 to $100,000.00"),
    (10000001, None, "cfo", "APR-05", "$100,000.01 and above"),
]

STANDARD_TERMS = {"Net 30", "Net 45"}


def band_for(total_cents: int):
    """Return (role, code, label) for a total, or None."""
    for low, high, role, code, label in BANDS:
        if total_cents >= low and (high is None or total_cents <= high):
            return role, code, label
    return None


def _band_rule(index):
    low, high, role, code, label = BANDS[index]
    title = role.replace("_", " ").title()

    def rule(ctx: RuleContext) -> RuleResult:
        total = ctx.invoice.total_cents
        if total is None:
            return not_applicable(code, "No total")
        if total >= low and (high is None or total <= high):
            return fired(code, "pending_approval", f"Band: {label} -> {title}")
        return not_applicable(code, f"Outside band ({label})")

    rule.__name__ = code.lower().replace("-", "_")
    return rule


apr_01 = _band_rule(0)
apr_02 = _band_rule(1)
apr_03 = _band_rule(2)
apr_04 = _band_rule(3)
apr_05 = _band_rule(4)


# --- time-based routing rules: they act during the approval workflow, not at
# --- the first evaluation, so at this point they do not apply.
def apr_06_no_response(ctx: RuleContext) -> RuleResult:
    return not_applicable("APR-06", "Response tracking happens during approval")


def apr_07_separation(ctx: RuleContext) -> RuleResult:
    return not_applicable("APR-07", "Approver assignment is checked during approval")


def apr_08_reminder(ctx: RuleContext) -> RuleResult:
    return not_applicable("APR-08", "Reminders are sent during approval")


def apr_09_escalate(ctx: RuleContext) -> RuleResult:
    return not_applicable("APR-09", "Escalation happens during approval")


def apr_10_delegation(ctx: RuleContext) -> RuleResult:
    return not_applicable("APR-10", "Delegation is applied during approval")


# --- payment terms (non-blocking: recorded, pipeline continues) --------------
def pay_04_negotiated(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    if vendor and vendor.payment_terms and vendor.payment_terms not in STANDARD_TERMS:
        return fired("PAY-04", "terms_override",
                     f"Negotiated terms on the vendor record: {vendor.payment_terms}")
    return not_applicable("PAY-04", "No negotiated terms")


def pay_03_discount(ctx: RuleContext) -> RuleResult:
    notes = (ctx.invoice.notes_raw or "").lower()
    if "discount" in notes or ("/" in notes and "net" in notes):
        return fired("PAY-03", "discount_flag", "Early-payment discount offered in the notes")
    return not_applicable("PAY-03", "No early-payment discount")


def pay_02_international(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    if vendor and vendor.is_international:
        return fired("PAY-02", "net_45", "International vendor: Net 45")
    return not_applicable("PAY-02", "Not international")


def pay_05_international_usd(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    if vendor and vendor.is_international and (ctx.invoice.currency or "USD").upper() == "USD":
        return fired("PAY-05", "net_45", "International vendor invoicing in USD: Net 45")
    return not_applicable("PAY-05", "Not international, or not USD")


def pay_01_domestic(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    if vendor and not vendor.is_international and (not vendor.payment_terms or vendor.payment_terms in STANDARD_TERMS):
        return fired("PAY-01", "net_30", "Domestic vendor, standard terms: Net 30")
    return not_applicable("PAY-01", "Not a standard-terms domestic vendor")


def exc_01_override(ctx: RuleContext) -> RuleResult:
    # A denied invoice can only be revived by a written CFO override, which is a
    # deliberate human action in the workflow, never an automatic evaluation.
    return not_applicable("EXC-01", "Override is a manual CFO action")


RULES = [
    # Terms first (non-blocking), so they are recorded before a band stops here.
    pay_04_negotiated,
    pay_03_discount,
    pay_02_international,
    pay_05_international_usd,
    pay_01_domestic,
    # Band routing (blocking): exactly one band matches the total.
    apr_01, apr_02, apr_03, apr_04, apr_05,
    # Workflow-time rules (do not apply at first evaluation).
    apr_06_no_response, apr_07_separation, apr_08_reminder,
    apr_09_escalate, apr_10_delegation, exc_01_override,
]