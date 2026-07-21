# Use Cases

Who uses the system and what they do with it. Each use case follows a standard template: objective, actors, conditions, failure outcomes, and a step-by-step flow showing what the actor does and how the system responds.

## Actors

| Actor | Type | What they do |
|---|---|---|
| AP Specialist | Primary | Submits invoices, corrects extraction errors, monitors status |
| Scheduler | System | Watches the inbox folder, triggers extraction and rule evaluation |
| Approver | Primary | Approves or rejects invoices at their authority level (APR-01–05) |
| Finance Specialist | Primary | Handles invoices routed to manual review |
| Receiving Clerk | Secondary | Confirms or corrects delivered quantities |
| Finance Director | Primary | Reviews escalated fraud flags; approves $50,001–$100,000 |
| CFO | Primary | Approves over $100,000; grants exception overrides |
| Vendor | External | Sends invoices — never touches the system |

<img width="1843" height="2178" alt="use-cases" src="https://github.com/user-attachments/assets/664c4e64-41bc-433b-b91f-373126ddbde1" />


## CRUD coverage

The invoice is the central record. Its full lifecycle:

| Operation | Use case | Note |
|---|---|---|
| Create | UC-01 Submit invoice, UC-02 Ingest from inbox | Two intake paths, one record |
| Read | UC-12 View status and audit | |
| Update | UC-04 Review and correct data, UC-06 Approve or reject | Field corrections and status changes; every change is recorded |
| Delete | UC-13 Void an invoice | **There is no delete.** The audit trail is append-only; voiding sets a terminal status and keeps the record for the 7-year retention requirement |

Vendors, purchase orders, receiving reports, budgets, and rules are reference data — read by the system, maintained outside it. They have no create/update/delete use cases here by design (see Scope).

---

## UC-01 — Submit Invoice

| Use Case | Submit Invoice |
| --- | --- |
| Objective | Add a new invoice into the system by manual upload |
| Business Event | A vendor invoice arrives by email or post and must be entered for processing |
| Primary Actor(s) | AP Specialist |
| Secondary Actor(s) | None |
| Pre-condition | User is logged in with the AP Specialist role. User is on the dashboard and clicks "Upload Invoice". |
| Post-condition | Invoice record created in Received state. Extraction starts automatically (UC-03). User is returned to the invoice list, where the new invoice appears. |
| Failure outcomes | File is not a PDF or image: user stays on the upload page with the message "File type not supported — upload a PDF or image." File exceeds the size limit: message "File too large (limit 20 MB)." |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User clicks "Upload Invoice" on the dashboard | Upload page is shown |
| 2 | User selects the invoice file and optionally enters a note | File name and size are displayed for confirmation |
| 3 | User submits the form | File type and size are validated. File is stored. Invoice record is inserted in Received state. A row is written to the status history. Extraction is queued (UC-03). User is forwarded to the invoice list. |
| 4 | User sees the invoice list with the new invoice in Received state | |

---

## UC-02 — Ingest Invoice from Inbox

| Use Case | Ingest Invoice from Inbox |
| --- | --- |
| Objective | Create invoice records automatically from files arriving in the monitored inbox folder |
| Business Event | A vendor emails an invoice; the attachment lands in the monitored folder |
| Primary Actor(s) | Scheduler (system, time-triggered) |
| Secondary Actor(s) | AP Specialist (notified of failures) |
| Pre-condition | The scheduler is running. A new file is present in the inbox folder. |
| Post-condition | One invoice record per file, in Received state, extraction queued. Processed files are moved to an archive folder so they are never ingested twice. |
| Failure outcomes | Unsupported file type: file is moved to a rejected folder and the failure is logged for the AP Specialist. Duplicate file name already archived: skipped and logged. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | (Every 60 seconds) scheduler wakes | Inbox folder is scanned for new files |
| 2 | — | Each supported file is stored, an invoice record is inserted in Received state, history row written, extraction queued (UC-03) |
| 3 | — | The source file is moved to the archive folder |
| 4 | — | Unsupported or duplicate files are moved to the rejected folder and logged |

---

## UC-03 — Extract Invoice Data

| Use Case | Extract Invoice Data |
| --- | --- |
| Objective | Read the invoice document and store its contents as structured fields |
| Business Event | An invoice record reaches Received state |
| Primary Actor(s) | Scheduler |
| Secondary Actor(s) | None |
| Pre-condition | Invoice is in Received state and its file is stored. |
| Post-condition | Every field stored with a confidence score and the source text it came from. Invoice is in Evaluating state (all fields confident) or Needs Review state (any field doubtful). |
| Failure outcomes | File unreadable or OCR returns nothing: state becomes Extraction Failed with the reason recorded. LLM returns malformed output twice: state becomes Needs Review with raw text attached. LLM API unavailable: invoice stays queued and is retried with backoff — nothing is lost. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | — | State set to Extracting. PDF checked for an embedded text layer |
| 2 | — | Text read directly (digital PDF) or via OCR (scan) |
| 3 | — | Text sent to the language model with a strict output schema |
| 4 | — | Model returns fields plus the source text each was drawn from |
| 5 | — | Arithmetic validated (lines sum to subtotal; subtotal + freight + tax = total). Vendor ID and PO number resolved against reference tables. Dates parsed. |
| 6 | — | Confidence scored per field |
| 7 | — | All fields ≥ 0.90: state becomes Evaluating (UC-05). Any field below: state becomes Needs Review (UC-04). |

Note on step 5: a vendor or PO that fails to resolve does **not** stop extraction. The record continues, and rule VEN-01 or MAT-01 denies it properly with a reason a person can read.

---

## UC-04 — Review and Correct Extracted Data

| Use Case | Review and Correct Extracted Data |
| --- | --- |
| Objective | Update extracted fields that the system read with low confidence |
| Business Event | An invoice enters Needs Review state |
| Primary Actor(s) | AP Specialist |
| Secondary Actor(s) | None |
| Pre-condition | User is logged in as AP Specialist. Invoice is in Needs Review. User opens it from the review queue. |
| Post-condition | Corrections stored alongside the original values. Invoice is in Evaluating state. Accuracy metric updated. |
| Failure outcomes | Document genuinely unreadable: user marks it Extraction Failed and handles it outside the system. User submits a correction that fails validation (e.g. totals still don't reconcile): the form is redisplayed with the failing check named. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User opens an invoice from the review queue | Document image shown beside extracted fields. Low-confidence fields highlighted, each with the model's quoted source text |
| 2 | User compares fields against the document and corrects any errors | |
| 3 | User submits | Corrections validated. Original and corrected values both stored. State set to Evaluating (UC-05). User forwarded to the review queue. |
| 4 | User sees the review queue without the corrected invoice | |

The specialist corrects **data**, not decisions. Approval happens in UC-06, by whoever the routing rules name — never here.

---

## UC-05 — Evaluate Invoice Against Business Rules

| Use Case | Evaluate Invoice Against Business Rules |
| --- | --- |
| Objective | Apply the payment policy to a confirmed invoice and produce one outcome |
| Business Event | An invoice reaches Evaluating state |
| Primary Actor(s) | Scheduler |
| Secondary Actor(s) | None |
| Pre-condition | Extraction confirmed. Active rules present in the rules table. |
| Post-condition | One outcome state. A pass/fail/not-applicable result recorded for every active rule. History row written naming the deciding rule. |
| Failure outcomes | Rules table empty or unloadable: evaluation halts, invoice stays in Evaluating, error logged — the system never guesses at policy. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | — | Active rules loaded from the rules table |
| 2 | — | Stages run in order 1–9: completeness, duplicates, fraud, vendor, PO/receiving match, variance, budget, auto-approval, routing |
| 3 | — | Every rule writes its result and reason to the evaluation table |
| 4 | — | First stage producing a terminal outcome stops evaluation |
| 5 | — | State set to that outcome; history row written with the rule code. Auto-approval (AUTO-01) requires all checks clean; any fraud flag at stage 3 blocks every later approval path. |

---

## UC-06 — Approve or Reject Invoice

| Use Case | Approve or Reject Invoice |
| --- | --- |
| Objective | Update the invoice with a human payment decision |
| Business Event | An invoice is routed to an approver's queue |
| Primary Actor(s) | Approver (resolved by amount: Purchasing Supervisor up to CFO, APR-01–05) |
| Secondary Actor(s) | None |
| Pre-condition | User is logged in with an approver role. Invoice is in Pending Approval and assigned to them. |
| Post-condition | Invoice is Approved or Denied. Decision recorded in history with the approver's name — every payment decision is attributable to a person. |
| Failure outcomes | Approver rejects without entering a reason: form redisplayed, reason required. Approver is the person who entered the invoice: APR-07 blocks the action and reassigns to the next authority level. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User opens an invoice from their approval queue | Document, extracted data, and every rule result shown. Discount deadline displayed if PAY-03 found one |
| 2 | User reviews and clicks Approve or Reject (reason required on reject) | |
| 3 | User submits | Separation of duties checked (APR-07). State set to Approved or Denied. History row written with the user's name and reason. User forwarded to their queue. |
| 4 | User sees their queue without the decided invoice | |

---

## UC-07 — Perform Manual Review

| Use Case | Perform Manual Review |
| --- | --- |
| Objective | Resolve an invoice a rule routed to manual review |
| Business Event | A rule with outcome Manual Review fires (e.g. price variance 2–5%, partial shipment, new vendor) |
| Primary Actor(s) | Finance Specialist |
| Secondary Actor(s) | None |
| Pre-condition | User is logged in as Finance Specialist. Invoice is in Manual Review state. |
| Post-condition | Invoice moved to Approved, Denied, or Returned to Vendor, with the reason and the specialist's name in history. |
| Failure outcomes | Decision submitted without a reason: form redisplayed, reason required. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User opens an invoice from the manual review queue | Document, data, and the specific rule(s) that triggered review are shown |
| 2 | User investigates (contacts vendor, checks contract, verifies freight) | |
| 3 | User records the resolution and a reason | State updated. History row written. User forwarded to the queue. |

---

## UC-08 — Investigate Quantity Discrepancy

| Use Case | Investigate Quantity Discrepancy |
| --- | --- |
| Objective | Resolve an invoice billing more than was received |
| Business Event | MAT-05 fires — invoiced quantity exceeds the receiving report |
| Primary Actor(s) | Receiving Clerk |
| Secondary Actor(s) | Finance Specialist |
| Pre-condition | Invoice is in Warehouse Check state. |
| Post-condition | Either the receiving record is corrected and the invoice returns to Evaluating for a fresh rule pass, or the discrepancy is confirmed and the invoice moves to Manual Review for vendor follow-up. |
| Failure outcomes | No response within the 5-day exception target: invoice appears on the overdue report to the AP Manager. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | Clerk opens the invoice from the warehouse queue | Invoice lines shown beside receiving report lines, differences highlighted |
| 2 | Clerk checks the physical delivery records | |
| 3a | Goods were received — clerk corrects the receiving record | Invoice state set back to Evaluating; rules re-run (UC-05) |
| 3b | Goods were not received — clerk confirms the discrepancy | Invoice state set to Manual Review with the finding attached (UC-07) |

---

## UC-09 — Review Escalated Fraud Flag

| Use Case | Review Escalated Fraud Flag |
| --- | --- |
| Objective | Apply senior judgement to an invoice showing a fraud indicator |
| Business Event | Any FRD rule fires during evaluation |
| Primary Actor(s) | Finance Director |
| Secondary Actor(s) | None |
| Pre-condition | User is logged in as Finance Director. Invoice is in Escalated state. |
| Post-condition | Invoice is Approved (false alarm) or Denied (confirmed concern), with the finding recorded. |
| Failure outcomes | Decision without a documented finding: form redisplayed, finding required — escalation decisions carry audit weight. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User opens an invoice from the escalation queue | Document, data, and the specific fraud indicator(s) shown with their evidence (e.g. "banking details changed 12 days ago") |
| 2 | User investigates | |
| 3 | User records approve or deny with a finding | State updated. History row written. |

A flag is a request for judgement, not a verdict. The indicators are deliberately over-sensitive, so most escalations should end approved — that is the accepted cost of the zero-false-approval guardrail.

---

## UC-10 — Override a Denied Invoice

| Use Case | Override a Denied Invoice |
| --- | --- |
| Objective | Approve an invoice the rules denied, under the written-exception policy |
| Business Event | A denied invoice must be paid for a documented business reason (e.g. emergency replenishment) |
| Primary Actor(s) | CFO |
| Secondary Actor(s) | Finance Director (may prepare the case) |
| Pre-condition | Invoice is in Denied state. Written justification exists. |
| Post-condition | Invoice is Approved with an override marker. The original denial, the justification, and the CFO's identity are all preserved in history. |
| Failure outcomes | Override attempted by any role other than CFO: blocked with "Only the CFO may override a denial." Justification not attached: form redisplayed. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | CFO opens the denied invoice | Denial reason and full rule trail shown |
| 2 | CFO attaches the written justification and confirms the override | Role verified. State set to Approved with override flag. History row written with justification attached. Nothing about the original denial is altered or removed. |

---

## UC-11 — Return Invoice to Vendor

| Use Case | Return Invoice to Vendor |
| --- | --- |
| Objective | Send an incomplete invoice back for correction |
| Business Event | VAL-01 fires — required information is missing |
| Primary Actor(s) | Finance Specialist |
| Secondary Actor(s) | Vendor (receives the return notice) |
| Pre-condition | Invoice is in Manual Review with a completeness failure. |
| Post-condition | Invoice is in Returned to Vendor state. A return notice listing the missing fields is generated. If the vendor resubmits, it arrives as a new invoice (UC-01/UC-02) — the returned record stays closed. |
| Failure outcomes | None beyond standard validation; returning is always available for incomplete invoices. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User opens the invoice | Missing required fields listed (from the VAL-01 result) |
| 2 | User confirms the return | State set to Returned to Vendor. Return notice generated listing the missing items. History row written. |

---

## UC-12 — View Invoice Status and Audit Trail

| Use Case | View Invoice Status and Audit Trail |
| --- | --- |
| Objective | Read the current state and full history of any invoice |
| Business Event | Someone asks "where is invoice 4471 and who touched it?" |
| Primary Actor(s) | AP Specialist |
| Secondary Actor(s) | AP Manager, auditors |
| Pre-condition | User is logged in. |
| Post-condition | User has seen the current state, every transition with actor and timestamp, every rule result, and every field correction. No state is changed by viewing. |
| Failure outcomes | Invoice number not found: "No invoice matches" with a search suggestion. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User searches by invoice number, vendor, or status | Matching invoices listed |
| 2 | User opens an invoice | Timeline shown: every status change with who and when, every rule result with its reason, every correction with before and after values |

---

## UC-13 — Void an Invoice

| Use Case | Void an Invoice |
| --- | --- |
| Objective | Close an invoice record that should never be processed, without deleting it |
| Business Event | An invoice was ingested in error (wrong company's mail, a statement rather than an invoice, a test file) |
| Primary Actor(s) | AP Manager |
| Secondary Actor(s) | None |
| Pre-condition | User is logged in as AP Manager. Invoice is not in a terminal paid state (Approved invoices cannot be voided — they require the treasury process). |
| Post-condition | Invoice is in Voided state with the reason recorded. The record, its file, and its history remain permanently — voiding hides it from working queues, nothing more. |
| Failure outcomes | Void attempted on an Approved invoice: blocked with "Approved invoices cannot be voided." Void without a reason: form redisplayed. |

| Flow of Events | Actor | System |
| --- | --- | --- |
| 1 | User opens the invoice and clicks Void | Reason form shown |
| 2 | User enters the reason and confirms | Role verified. State set to Voided. History row written. Invoice removed from all working queues but remains searchable in UC-12. |

There is deliberately no hard delete anywhere in the system. The audit trail is append-only and records are retained seven years — "delete" in this domain means *void and keep*.

---

## Traceability

| Pain point | Goal | Use case | Rules | Tests |
|---|---|---|---|---|
| Manual data entry | Read invoices automatically | UC-01, UC-02, UC-03 | VAL-02–04 | TC-01–08 |
| Data-entry errors | Reduce errors | UC-03, UC-04 | VAL-02 | TC-09–14 |
| Policy applied from memory | Apply policy consistently | UC-05 | Full catalog | TC-15–40 |
| Terms buried in notes | Capture discounts | UC-03, UC-06 | PAY-03 | TC-41–44 |
| Approver chosen by habit | Route automatically | UC-05, UC-06 | APR-01–07 | TC-45–52 |
| No status visibility | Track status and audit | UC-12 | — | TC-53–56 |
| Duplicates undetected | Prevent duplicate payment | UC-05 | DUP-01, DUP-02 | TC-57–60 |
| No fraud control | Screen for fraud | UC-05, UC-09 | FRD-01–07 | TC-61–68 |
| No PO verification | Three-way match | UC-05, UC-08 | MAT-01–08 | TC-69–78 |
| Mistaken ingestion | Clean record-keeping | UC-13 | — | TC-79–80 |

Reading a row left to right: a problem, the goal that answers it, the use cases that deliver it, the rules that encode it, and the tests that will prove it. Test IDs are reserved; they are written in the testing stage.

## Decisions reflected here

| Decision | Effect |
|---|---|
| D-08 | UC-06: reminder at 3 business days, escalation to the next band at 5 |
| D-09 | UC-06: delegation is explicit and dated; the delegate acts under the delegator's limit |
| D-10 | UC-10: the CFO authenticates and performs the override; the justification is an attachment |
| D-11 | UC-12: all AP staff may view any invoice; fraud detail is restricted to AP Manager, Finance Director, Controller, and CFO |

Full reasoning in [Design Decisions](design-decisions.md).
