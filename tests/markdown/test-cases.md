# Test Cases

*Wasatch Outdoor Supply Co. — invoice processing workflow*

Eighty-four cases, TC-01 to TC-84. Each names what it verifies, the input it runs on (an invoice from the [scenario matrix](sample-data.md) or a specific condition), the outcome the system must produce, and the rule or decision it traces to. Expected results are observable states or records, so each case can pass or fail without judgement.

---

## Intake, extraction and validation — TC-01 to TC-08

Reading the document correctly, and catching arithmetic, date, and currency problems before any rule runs.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-01 | Accept a valid upload | A digital PDF invoice | Invoice created in Received; extraction queued | FR-01 |
| TC-02 | Read a digital PDF | INV-2601 (text-based) | Header fields populated, each with its source text | FR-05 |
| TC-03 | Read a scan | INV-2614 (scanned image) | OCR path used; OCR-sourced fields start at lower confidence | FR-06 |
| TC-04 | Read line items | Any multi-line invoice | Each line has description, quantity, unit price, line total | FR-06 |
| TC-05 | Arithmetic reconciles | A clean invoice | Lines sum to subtotal; subtotal + freight + tax = total; VAL-02 passes | VAL-02 |
| TC-06 | Arithmetic mismatch | An invoice whose total ≠ its parts | VAL-02 fails; invoice to Needs Review; no money field trusted | VAL-02 |
| TC-07 | Non-USD currency | INV-2610 (CA$) | VAL-04 routes to Manual Review; no conversion attempted | VAL-04 |
| TC-08 | Unparseable date | An invoice with a malformed date | VAL-03 lowers confidence and flags the field | VAL-03 |

## Confidence and review — TC-09 to TC-14

The gate between automatic and human handling, and the correction path.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-09 | Confident invoice proceeds | All fields ≥ 0.90 | Invoice moves to Evaluating without review | D-12 |
| TC-10 | Doubtful field flagged | INV-2614, one field 0.70–0.89 | Invoice to Needs Review; field highlighted | D-12 |
| TC-11 | Very low field required | One field below 0.70 | Invoice to Needs Review; field blank and required | D-12 |
| TC-12 | Correction stored | Reviewer fixes a low-confidence field | Original and corrected values both stored; invoice to Evaluating | UC-04, D-13 |
| TC-13 | Confident value corrected | Reviewer edits a field scored above 0.90 | Correction saved and logged as a confidence miss | D-13 |
| TC-14 | Correction still invalid | A correction that still fails arithmetic | Form redisplayed naming the failing check; state unchanged | UC-04 |

## Rule evaluation — TC-15 to TC-40

The policy applied. Auto-approval, variance, vendor, completeness, payment terms, budget, and overrides.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-15 | Auto-approve a clean invoice | INV-2601 (all AUTO-01 conditions met) | Outcome is Auto-Approve | AUTO-01 |
| TC-16 | Amount blocks auto-approval | INV-2601 at $1,000 or more | Not auto-approved; routed to a human | AUTO-01 |
| TC-17 | Fraud flag blocks auto-approval | INV-2601 with a fraud flag set | Not auto-approved; escalated | AUTO-01, FR-21 |
| TC-18 | Variance blocks auto-approval | INV-2601 with 2% or greater variance | Not auto-approved | AUTO-01 |
| TC-19 | Price within tolerance | Unit price within 2% of contract | Variance check passes | VAR-01 |
| TC-20 | Price over tolerance | INV-2611 (8% over contract) | Denied, reason states the actual percentage | VAR-01 |
| TC-21 | Total over PO | Invoice total more than 5% above its PO | Denied | VAR |
| TC-22 | Total under PO | Invoice total more than 5% below its PO | Manual Review, not denial | VAR-07, D-04 |
| TC-23 | Variance at the boundary | Variance of exactly 2% | Treated per the rule's boundary definition | VAR-01 |
| TC-24 | Variance reason is specific | Any variance failure | Recorded reason gives the percentage, not just "failed" | FR-19 |
| TC-25 | Approved vendor passes | An active approved vendor | Vendor check passes | VEN-01 |
| TC-26 | Unknown vendor denied | An invoice naming an unlisted vendor | Denied with the specific reason | VEN-01 |
| TC-27 | Unapproved vendor denied | A vendor not on the approved list | Denied | VEN-02 |
| TC-28 | Expired contract flagged | A vendor whose contract has lapsed | Flagged per rule | VEN-03 |
| TC-29 | Complete invoice passes | All required fields present | Completeness check passes | VAL-01 |
| TC-30 | Missing PO returned | INV-2615 (no PO number) | Returned to Vendor | VAL-01 |
| TC-31 | Several fields missing | An invoice missing multiple required fields | Returned to Vendor; all missing fields listed | VAL-01 |
| TC-32 | Return notice is accurate | The returned invoice above | Notice lists exactly the fields that were missing | UC-11 |
| TC-33 | Domestic default terms | Domestic vendor, no negotiated terms | Net 30 applied | PAY-01 |
| TC-34 | International default terms | International vendor, no negotiated terms | Net 45 applied | PAY-02 |
| TC-35 | Negotiated terms win | A vendor with negotiated terms on record | Negotiated terms override the default | PAY-04 |
| TC-36 | International, USD invoice | International vendor invoicing in USD | Net 45 applied; VAL-04 does not fire | PAY-05, D-07 |
| TC-37 | Budget available passes | A department with sufficient budget | BUD-01 passes | BUD-01 |
| TC-38 | Budget exhausted | INV-2616 against Operations ($5,000 left) | Pending Budget Approval | BUD-01 |
| TC-39 | CFO override | CFO overrides a denied invoice with justification | Approved with the override and justification recorded | EXC-01 |
| TC-40 | Non-CFO override blocked | Any non-CFO attempts an override | Blocked with 403; nothing changes | EXC-01, NFR-07 |

## Discount capture — TC-41 to TC-44

Reading early-payment terms out of the notes and putting the deadline in front of the approver.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-41 | Parse discount terms | INV-2603 notes read "2/10 Net 30" | PAY-03 extracts the discount and its deadline | PAY-03 |
| TC-42 | Surface the deadline | INV-2603 at approval | Deadline shown at the top of the approve screen | FR-28 |
| TC-43 | No terms, no banner | An invoice with no discount terms | No discount banner appears | PAY-03 |
| TC-44 | Deadline is correct | INV-2603, invoice date plus ten days | Deadline equals invoice date + 10 days | PAY-03 |

## Routing — TC-45 to TC-52

Each invoice to the correct approver by amount, and the separation-of-duty and delegation rules.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-45 | Band 1 | INV-2602 ($1,850) | Routed to the Purchasing Supervisor | APR-01 |
| TC-46 | Band 2 | INV-2603 ($8,250) | Routed to the Department Manager | APR-02 |
| TC-47 | Band 3 | INV-2604 ($18,450) | Routed to the Operations Director | APR-03 |
| TC-48 | Band 4 | INV-2605 ($72,000) | Routed to the Finance Director | APR-04 |
| TC-49 | Band 5 | INV-2606 ($128,000) | Routed to the CFO | APR-05 |
| TC-50 | Band boundary | $10,000.00 then $10,000.01 | First to Band 2, second to Band 3; no gap | D-01 |
| TC-51 | Separation of duty | Approver is the person who entered the invoice | Blocked and reassigned to the next authority | APR-07 |
| TC-52 | Delegation | An absent approver with a dated delegation | Delegate acts under the delegator's limit; both names recorded | APR-10, D-09 |

## Status and audit — TC-53 to TC-56

Answering "where is invoice 4471", and the guarantees that make the answer trustworthy.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-53 | Find any invoice | A search by invoice number | Current state and full history returned | UC-12 |
| TC-54 | History is append-only | An attempt to update or delete a history row | Rejected by the database; the row is unchanged | UC-12 |
| TC-55 | Reminder and escalation | An approver inactive for 3 then 5 business days | Reminder recorded at 3; escalation at 5 naming the original approver | APR-08, APR-09, D-08 |
| TC-56 | Fraud detail restricted | A user without the right role opens a flagged invoice | Fraud detail hidden; visible only to AP Manager, Finance Director, Controller, CFO | D-11 |

## Duplicates — TC-57 to TC-60

Catching the same invoice twice before it is paid twice.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-57 | Exact duplicate | INV-2608 (same vendor and number as INV-2604) | Denied at stage 2 | DUP-01 |
| TC-58 | Same number, other vendor | An invoice reusing a number under a different vendor | Not a duplicate; proceeds | DUP-01 |
| TC-59 | Near duplicate | Same vendor, amount, and date; a new number | Flagged for review | DUP-02 |
| TC-60 | Never reaches approval | The duplicate from TC-57 | Denied before any routing occurs | DUP-01 |

## Fraud — TC-61 to TC-68

The two fraud rules the dataset arms, and the boundaries that keep them from firing on noise.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-61 | Recent banking change | INV-2612 (vendor changed bank < 30 days ago) | FRD-01 fires; invoice Escalated | FRD-01 |
| TC-62 | Old banking change | The same vendor, change more than 30 days ago | FRD-01 does not fire | FRD-01 |
| TC-63 | Escalation routes correctly | The escalated invoice above | Appears in the Finance Director / Controller / CFO queue | FRD-01 |
| TC-64 | Fraud blocks approval | Any invoice with an active fraud flag | Cannot auto-approve or follow any approval path | FR-21 |
| TC-65 | Structuring pattern | INV-2613, third vendor invoice in 30 days, each 90–100% of a band ceiling | FRD-03 fires; invoice Escalated | FRD-03, D-05 |
| TC-66 | Two is not a pattern | Only two such invoices | FRD-03 does not fire | FRD-03, D-05 |
| TC-67 | Outside the band window | Invoices below 90% of the ceiling | FRD-03 does not fire | FRD-03, D-05 |
| TC-68 | Fraud reason recorded | Either fraud case | Reason stored; visible only to permitted roles | D-11 |

## Three-way match — TC-69 to TC-78

The core approval test: invoice against purchase order against receiving report.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-69 | No purchase order | INV-2607 (no PO) | Denied with the specific reason | MAT-01 |
| TC-70 | No receiving report | An invoice whose PO has no receipt | Denied | MAT-03 |
| TC-71 | All three agree | A fully matching invoice | Match passes | MAT-01 to MAT-05 |
| TC-72 | Quantity over receipt | Invoice quantity exceeds quantity received | Routed to Warehouse Investigation | MAT-05 |
| TC-73 | Freight over contract | INV-2609 (freight 15% over) | Manual Review | MAT, VAR |
| TC-74 | Price disagrees with PO | Unit price beyond tolerance from the PO | Flagged | MAT-04 |
| TC-75 | Partial receipt | A PO received in part | Handled per rule, not silently approved | MAT-07 |
| TC-76 | Multiple POs | An invoice referencing more than one PO | Manual Review | MAT-06, D-16 |
| TC-77 | Valid approved PO | An invoice against an approved PO | Passes the PO check | MAT-02 |
| TC-78 | Match reason is specific | Any match failure | Reason names which leg failed | FR-19 |

## Ingestion gate — TC-79 to TC-80

The two cases that never become invoice records.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-79 | Reject a non-invoice | A `.txt` file in the watched folder | Moved to the rejected folder and logged; no invoice created | FR-03 |
| TC-80 | Never ingest twice | An already-archived file re-scanned | No second record created | FR-04 |

## Coverage completeness — TC-81 to TC-84

Four cases added after the traceability matrix showed these requirements had only indirect coverage.

| ID | Objective | Input | Expected result | Traces to |
|---|---|---|---|---|
| TC-81 | Rules are data, not code | A threshold changed in the rules table | New value takes effect with no code change or redeploy | FR-20, NFR-13 |
| TC-82 | Rejection needs a reason | An approver rejects with no reason entered | Refused; form redisplayed asking for a reason | FR-27, UC-06 |
| TC-83 | Void, never delete | An AP Manager voids an invoice | Leaves working queues, stays searchable with full history | FR-36, UC-13 |
| TC-84 | Aging report | Invoices past their processing target | Listed on the aging report | FR-40, UC-12 |

---

## Priority

The critical-path cases — those that guard the zero-false-approval rule — are TC-15 to TC-18 (auto-approval), TC-57 and TC-60 (duplicates), TC-61 to TC-67 (fraud), and TC-69 to TC-72 (match). A release is blocked while any of these fails, regardless of the rest of the suite.
