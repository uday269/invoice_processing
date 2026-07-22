# Design Decisions

*Wasatch Outdoor Supply Co. — invoice processing workflow*

Where the approval policy was silent, ambiguous, or self-contradictory, a decision was made and recorded here with its reasoning. This is the reference when the code and the policy appear to disagree.

Each decision names the problem, the choice, and why the alternative was rejected.

---

## D-01 — Approval bands leave a gap

**Problem.** The policy lists "$2,500 – $10,000" then "$10,001 – $50,000". An invoice for $10,000.50 falls in neither band and has no approver. The same gap exists at the $50,000 and $100,000 boundaries.

**Decision.** Bands are defined as continuous ranges to the cent, with the upper bound inclusive:

| Band | Range | Approver |
|---|---|---|
| 1 | up to $2,499.99 | Purchasing Supervisor |
| 2 | $2,500.00 – $10,000.00 | Department Manager |
| 3 | $10,000.01 – $50,000.00 | Operations Director |
| 4 | $50,000.01 – $100,000.00 | Finance Director |
| 5 | $100,000.01 and above | CFO |

**Why.** The policy's intent is obvious — the whole-dollar figures were written for humans, not for a comparison operator. Rounding invoice totals to whole dollars before comparison was rejected: it would change the amount an approver sees from the amount on the invoice.

---

## D-02 — The 180-day rule has no date to work from

**Problem.** An invoice is denied if submitted more than 180 days after **shipment**, but shipment date is not in the policy's own required-fields list. The rule cannot run.

**Decision.** The 180-day clock runs from the **goods received date on the receiving report**, not a vendor-asserted shipment date.

**Why.** The received date is internal, verifiable, and already required for the three-way match. A shipment date printed by a vendor is unverifiable and exactly the field a bad actor would adjust. An invoice with no receiving report is denied by MAT-03 before this rule is reached, so there is no case where the date is missing.

**Effect.** `shipment_date` is removed from the invoice table. VAL-05 is restated: *invoice submitted more than 180 days after goods were received*.

---

## D-03 — Budget data has no defined source or period

**Problem.** Budget availability is an approval criterion, but nothing says where budget figures come from or what period they cover.

**Decision.** A `budget` reference table holds one row per department per fiscal year, with an amount budgeted and a running amount committed. Fiscal year is the calendar year. BUD-01 passes when *budgeted − committed ≥ invoice total*. An approved invoice increases the committed amount.

**Why.** Annual budgets with a running balance are how an organisation of this size operates, and it makes BUD-01 a single arithmetic check. Monthly periods were rejected: a large Q1 equipment purchase would fail a monthly check despite being fully budgeted for the year.

---

## D-04 — Under-billing is not addressed

**Problem.** Variance rules deny an invoice more than 5% **above** the PO. The policy is silent on an invoice materially **below** it.

**Decision.** An invoice more than 5% below the PO total goes to **Manual Review**, not automatic approval and not denial. New rule VAR-07.

**Why.** Under-billing costs the company nothing directly, so denial is disproportionate. But it almost always signals something real — a partial shipment, a missed line, or a pricing error that will produce a second invoice later. Approving it silently loses that signal. Auto-approving under-billed invoices was rejected as the option that looks favourable in the short term and creates reconciliation problems later.

---

## D-05 — Fraud rule FRD-03 is undefined

**Problem.** "Multiple invoices just below approval limits" defines neither *multiple*, *just below*, nor the window.

**Decision.** Three or more invoices from the same vendor within 30 days, each totalling between 90% and 100% of any band ceiling.

**Why.** Structuring to avoid an approval threshold requires repetition to be worthwhile, so two invoices is noise and three is a pattern. Ten percent is wide enough to catch deliberate structuring and narrow enough to avoid flagging every mid-sized invoice. These values live in the rule's `parameters` column and can be tuned without a code change.

---

## D-06 — Auto-approval versus the Purchasing Supervisor

**Problem.** Invoices under $1,000 can be auto-approved, but they also fall within the Purchasing Supervisor's band. Does auto-approval remove that oversight?

**Decision.** Auto-approval proceeds without waiting for the supervisor, but the supervisor receives a daily digest of every auto-approved invoice and can reverse any of them before payment is issued.

**Why.** Requiring the supervisor to act first would eliminate the speed benefit entirely — the invoices that qualify are precisely the ones not worth a human's time. Removing oversight altogether would leave a class of payments nobody ever sees. A digest with a reversal window preserves both.

---

## D-07 — International vendors and foreign currency are conflated

**Problem.** The policy sets Net 45 for international suppliers and routes foreign-currency invoices to manual review, without saying whether these always coincide.

**Decision.** They are independent attributes. `vendor.is_international` drives payment terms; `invoice.currency` drives the manual-review routing. An international vendor invoicing in USD gets Net 45 and no manual review.

**Why.** Many international suppliers invoice in USD by contract. Treating the two as one attribute would send every international invoice to manual review unnecessarily, working directly against the guardrail that caps manual handling at 20%.

---

## D-08 — No consequence for an approver who does nothing

**Problem.** The policy sets a three-business-day target for department approval but specifies nothing when it passes.

**Decision.** At three business days the approver receives a reminder. At five business days the invoice escalates to the next authority band, recorded in history as an escalation with the original approver named.

**Why.** A target with no consequence is what produces the current four-day average. Five days aligns with the policy's own exception-review target. The escalation is recorded rather than silent, so a pattern of non-response is visible to the Controller.

---

## D-09 — Delegation during absence

**Problem.** The Controller confirmed that when someone is on leave, invoices are approved by whoever is available. That is the behaviour this system exists to stop, but absence is a real problem.

**Decision.** Delegation must be explicit and recorded, with start and end dates. The delegate acts under the **delegator's** authority limit, and history records both names: acted-by and acting-for.

**Why.** Informal delegation is indistinguishable from a control failure in an audit. Making it explicit preserves the flexibility while keeping the record honest. Letting a delegate use their own limit was rejected — that would let a $200,000 invoice be approved by someone with a $10,000 limit.

---

## D-10 — CFO override mechanism

**Problem.** Overriding a denial requires written CFO approval. Is an uploaded signed document sufficient, or does the CFO need to act in the system?

**Decision.** The CFO authenticates and performs the override themselves. The written justification is attached as supporting evidence.

**Why.** The entire audit requirement is that every payment decision is attributable to a named, authenticated person. A PDF that someone else uploads proves only that a file was uploaded. This is the single highest-consequence action in the system and the one most worth an extra login.

---

## D-11 — Who can see invoice status

**Problem.** Should status be visible to all AP staff or only the person who submitted the invoice?

**Decision.** All AP staff can view all invoices and their full history. Approvers see their own queue plus read access to everything. Fraud-flag detail and override justifications are restricted to the AP Manager, Finance Director, Controller, and CFO.

**Why.** Restricting visibility to the submitter recreates the problem the project is solving — nobody could answer "where is invoice 4471" while a colleague was out. Fraud detail is restricted because naming an indicator in front of the wrong person can compromise an investigation.

---

## D-12 — Confidence thresholds

**Decision.** Auto-accept a field at 0.90 and above; flag between 0.70 and 0.89; require entry below 0.70. Any single field below 0.90 sends the whole invoice to review.

These are starting values, stored as rule parameters and tuned against the labelled invoice set during testing. They are deliberately cautious: the cost of an unnecessary review is a minute of a clerk's time, and the cost of a wrong auto-approval is the guardrail we refuse to breach.

---

## D-13 — Reviewers may correct any field

**Decision.** Every extracted field is editable during review, not only the low-confidence ones. A correction to a field the system scored above 0.90 is logged as a confidence miss.

**Why.** A confident wrong value is more dangerous than an uncertain one, because nothing else will catch it. Those corrections are also the most valuable tuning signal we get.

---

## D-14 — Extraction retry policy

**Decision.** A failed model call is retried three times with exponential backoff (1s, 5s, 25s). After the third failure the invoice moves to Needs Review with the raw extracted text attached, so a person can key it manually. The invoice is never lost and never silently abandoned.

---

## D-15 — Poor OCR results

**Decision.** When OCR returns partial text, the invoice goes to Needs Review with whatever was read and the rest blank — not to Extraction Failed. Extraction Failed is reserved for documents that yield nothing at all.

**Why.** Partial extraction still saves the clerk work. Manual entry is an accepted path, not a system failure.

---

## D-16 — One receiving report covers one purchase order

**Decision.** The data model assumes a single PO per receiving report. An invoice referencing multiple POs goes to manual review under the existing rule MAT-06.

**Why.** Consolidated receiving across POs is real but uncommon, and modelling it would require a many-to-many join through every matching query. The manual review path handles the exception without complicating the common case.

---

## D-17 — Vendor contact for returned invoices

**Decision.** The vendor table carries an email address. UC-11 needs a destination for the return notice.

**Why.** Returning an invoice to a vendor with no way to reach them is not a completed use case.

---

## D-18 — Money is stored as integer cents

**Problem.** SQLite has no exact decimal type. A column declared `NUMERIC(12,2)` is held as floating point, where `0.1 + 0.2` does not equal `0.3`.

**Decision.** Every monetary column stores an integer number of cents: `total_cents`, not `total`. Conversion happens once, at the interface layer.

**Why.** The approval bands set by D-01 turn on the difference between $10,000.00 and $10,000.01. A one-cent floating-point error routes an invoice to the wrong approver, and the same class of error accumulates silently across variance and budget arithmetic. Integers are exact. The cost is a divide-by-100 at the edges; the alternative is a financial system that is occasionally wrong in ways nobody notices.

This holds if the database later moves to PostgreSQL. Storing money as integers is correct regardless of whether the engine offers a decimal type.
