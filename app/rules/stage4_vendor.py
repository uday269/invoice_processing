"""Stage 4 — vendor validation (VEN rules).

Is the vendor one we are allowed to pay? An unmatched or unapproved vendor is
denied; a very new vendor gets a human's eyes; a vendor whose contract has
lapsed is denied. A vendor that simply operates on POs without a contract is
fine — VEN-03 only judges a contract that exists.
"""
from __future__ import annotations

import datetime

from app.rules.context import RuleContext
from app.rules.outcome import RuleResult, fired, not_applicable, passed

VENDOR_MIN_AGE_MONTHS = 6


def _ref_date(ctx: RuleContext) -> datetime.date | None:
    return ctx.invoice_date or (ctx.received_at.date() if ctx.received_at else None)


def _months_between(earlier: datetime.date, later: datetime.date) -> int:
    months = (later.year - earlier.year) * 12 + (later.month - earlier.month)
    if later.day < earlier.day:
        months -= 1
    return months


def ven_01_not_approved(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    if vendor is None:
        return fired("VEN-01", "denied",
                     "Vendor on the invoice could not be matched to the approved list")
    if not vendor.is_approved:
        return fired("VEN-01", "denied", f"Vendor {vendor.vendor_code} is not approved")
    return passed("VEN-01", "Vendor is on the approved list")


def ven_02_new_vendor(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    reference = _ref_date(ctx)
    if vendor is None or not reference:
        return not_applicable("VEN-02", "No vendor or date to assess")
    try:
        onboarded = datetime.date.fromisoformat(vendor.onboarded_on[:10])
    except (ValueError, TypeError):
        return not_applicable("VEN-02", "Vendor onboarding date unavailable")
    months = _months_between(onboarded, reference)
    if months < VENDOR_MIN_AGE_MONTHS:
        return fired("VEN-02", "manual_review",
                     f"Vendor onboarded {onboarded.isoformat()} ({months} months ago)")
    return passed("VEN-02", f"Vendor onboarded {months} months ago")


def ven_03_contract(ctx: RuleContext) -> RuleResult:
    vendor = ctx.vendor
    if vendor is None:
        return not_applicable("VEN-03", "No vendor")
    contract = ctx.contract
    if contract is None:
        return not_applicable("VEN-03", "Vendor operates without a contract")
    if not contract.is_active:
        return fired("VEN-03", "denied", f"Contract {contract.contract_no} is inactive")
    reference = _ref_date(ctx)
    try:
        ends = datetime.date.fromisoformat(contract.ends_on[:10])
    except (ValueError, TypeError):
        ends = None
    if ends and reference and reference > ends:
        return fired("VEN-03", "denied",
                     f"Contract {contract.contract_no} expired {ends.isoformat()}")
    return passed("VEN-03", "Contract is active and valid")


RULES = [
    ven_01_not_approved,
    ven_02_new_vendor,
    ven_03_contract,
]