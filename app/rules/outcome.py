"""What a rule returns, and which outcomes stop evaluation.

Each rule reports one RuleResult: whether its check passed, failed (fired), or
did not apply, plus the status the invoice should take if it fired and a short
detail for the audit trail. The `result` value matches the rule_evaluation
table's allowed set exactly, so a result can be written straight to the record.
"""
from __future__ import annotations

from dataclasses import dataclass

# Outcomes that halt evaluation and become the invoice's status. Anything a rule
# produces that is NOT in this set (a passing check, an FRD-07 flag, a PAY terms
# note, an APR reminder) is recorded but does not stop the pipeline.
BLOCKING_OUTCOMES = frozenset({
    "auto_approved", "pending_approval", "pending_budget", "manual_review",
    "warehouse_check", "escalated", "approved", "denied", "returned_to_vendor",
    "voided",
})


@dataclass
class RuleResult:
    code: str                 # e.g. "MAT-01"
    result: str               # "pass" | "fail" | "not_applicable"
    outcome: str | None = None  # status to move to if it fired; else None
    detail: str = ""          # explanation recorded on the evaluation

    @property
    def fired(self) -> bool:
        return self.result == "fail"

    @property
    def is_blocking(self) -> bool:
        return self.fired and self.outcome in BLOCKING_OUTCOMES


# Constructors — read at the call site like plain English.

def passed(code: str, detail: str = "") -> RuleResult:
    """The check ran and the invoice is fine on this rule."""
    return RuleResult(code=code, result="pass", detail=detail)


def not_applicable(code: str, detail: str = "") -> RuleResult:
    """The rule did not apply to this invoice."""
    return RuleResult(code=code, result="not_applicable", detail=detail)


def fired(code: str, outcome: str, detail: str) -> RuleResult:
    """The check failed: the rule found a problem and proposes an outcome."""
    return RuleResult(code=code, result="fail", outcome=outcome, detail=detail)