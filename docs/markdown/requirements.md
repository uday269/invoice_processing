# Requirements

*Wasatch Outdoor Supply Co. — invoice processing workflow*

What the system must do, how well it must do it, and how we will know each requirement is met.

Three levels, each traceable to the one above:

| Level | Answers | Prefix |
|---|---|---|
| Business | Why are we building this? | BR |
| Functional | What must the system do? | FR |
| Non-functional | How well must it do it? | NFR |

Every functional requirement carries an acceptance criterion — a statement that can be tested and can fail. A requirement nobody can disprove is not a requirement.

---

## Business requirements

| ID | Requirement | Source |
|---|---|---|
| BR-01 | Invoice data must be captured without manual transcription | 11 minutes per invoice, ~73 hours a month |
| BR-02 | Data-entry errors reaching approval must fall below 1.5% | 6% error rate; two vendor overpayments last year |
| BR-03 | Company payment policy must be applied identically to every invoice | Policy currently applied from memory |
| BR-04 | Every invoice must reach the correct approver without human routing | 4-day average delay; occasional misrouting |
| BR-05 | Every payment decision must be attributable to a named person and permanently recorded | Audit requirement; 7-year retention |
| BR-06 | Early-payment discount terms must be surfaced before their deadline | Missed on ~20% of eligible invoices |
| BR-07 | Duplicate invoices must be detected before payment | One duplicate paid in 12 months |
| BR-08 | Fraud indicators must be detected and escalated before approval | No control exists today |
| BR-09 | Invoices must be verifiable against purchase orders and receiving records | Three-way match is the core approval test in the policy |

---

## Functional requirements

### Intake

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-01 | Accept invoice files by manual upload | A PDF or image upload creates an invoice in Received state and queues extraction | BR-01, UC-01 |
| FR-02 | Accept invoice files from a monitored folder without human action | A file placed in the folder produces an invoice record within 60 seconds | BR-01, UC-02 |
| FR-03 | Reject unsupported file types at intake | A .txt or .exe file is moved to the rejected folder and logged; no invoice record is created | UC-02 |
| FR-04 | Never ingest the same file twice | Re-running the scheduler over an archived file creates no second record | BR-07, UC-02 |

### Extraction

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-05 | Read header fields from an invoice document | Vendor, invoice number, dates, currency, subtotal, freight, tax, and total are populated for a digital PDF | BR-01, UC-03 |
| FR-06 | Read line items | Description, quantity, unit price, line total, and line tax are populated per line | BR-01, UC-03 |
| FR-07 | Read free-text notes and identify payment and discount terms | An invoice stating "2% if paid within 10 days" produces a discount rate and a computed deadline | BR-06, UC-03 |
| FR-08 | Process scanned invoices through OCR | A 300 dpi scan produces populated header fields | BR-01, UC-03 |
| FR-09 | Store the source text each extracted value came from | Every field has non-empty source text a reviewer can compare against the document | BR-02, UC-04 |
| FR-10 | Score confidence for each extracted field independently | Each field carries a score between 0.00 and 1.00 | BR-02, D-12 |
| FR-11 | Validate that extracted figures reconcile | Line totals plus freight plus tax must equal the invoice total within $0.01, or the invoice goes to review | BR-02, VAL-02 |
| FR-12 | Route any invoice with a field below 0.90 confidence to human review | An invoice with one field at 0.85 enters Needs Review; none of its fields are auto-accepted | BR-02, D-12 |

### Review and correction

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-13 | Present the invoice document alongside its extracted fields | Both are visible without leaving the page | BR-02, UC-04 |
| FR-14 | Highlight low-confidence fields and show their source text | Fields below 0.90 are visually distinguished | BR-02, UC-04 |
| FR-15 | Allow correction of any field, including confident ones | A correction to a field scored above 0.90 is saved and flagged as a confidence miss | D-13, UC-04 |
| FR-16 | Preserve original extracted values alongside corrections | Both values are retrievable after review | BR-02, BR-05 |

### Rule evaluation

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-17 | Evaluate every invoice against all active rules | Each invoice has one result row per active rule: pass, fail, or not applicable | BR-03, UC-05 |
| FR-18 | Evaluate rules in defined stage order, 1 through 9 | A duplicate invoice is denied at stage 2 and never reaches approval routing | BR-03, UC-05 |
| FR-19 | Record a human-readable reason with every rule result | A variance failure states the actual percentage, not just "failed" | BR-03, BR-05 |
| FR-20 | Store rules and their thresholds as data, not code | Changing the auto-approval limit requires no code change or redeployment | BR-03, D-05 |
| FR-21 | Block approval of any invoice with an active fraud flag | An invoice under $1,000 that would otherwise auto-approve is escalated when a fraud rule fires | BR-08, UC-05 |
| FR-22 | Detect duplicate invoices by vendor and invoice number | A resubmitted invoice number for the same vendor is denied | BR-07, DUP-01 |
| FR-23 | Match invoices against purchase orders and receiving reports | An invoice with no PO, or no receiving report, is denied with the specific reason | BR-09, MAT-01–03 |
| FR-24 | Auto-approve only invoices meeting every AUTO-01 condition | An invoice failing any one condition is not auto-approved | BR-03, AUTO-01 |

### Routing and approval

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-25 | Assign each invoice to an approver by amount band | A $12,000 invoice routes to the Operations Director | BR-04, APR-01–05 |
| FR-26 | Prevent the person who entered an invoice from approving it | The action is blocked and reassigned to the next authority level | BR-05, C-12 |
| FR-27 | Require a reason when an invoice is rejected | Submission without a reason is refused | BR-05, UC-06 |
| FR-28 | Display the discount deadline to the approver when one exists | An invoice with a 10-day discount shows the deadline date | BR-06, UC-06 |
| FR-29 | Remind an approver after 3 business days of inaction | A reminder is recorded against the invoice | D-08 |
| FR-30 | Escalate to the next band after 5 business days of inaction | The escalation is recorded naming the original approver | D-08 |
| FR-31 | Support explicit, dated delegation of approval authority | The delegate acts under the delegator's limit; history records both names | D-09 |

### Exceptions

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-32 | Queue invoices requiring manual review with the triggering rule attached | The reviewer sees which rule sent it there | UC-07 |
| FR-33 | Route quantity discrepancies to Receiving with invoice and receiving lines compared | Differences are visible side by side | UC-08, MAT-05 |
| FR-34 | Return incomplete invoices to the vendor with the missing fields listed | The notice names each missing required field | UC-11, VAL-01 |
| FR-35 | Allow the CFO, and only the CFO, to override a denial | Any other role is refused; the original denial remains visible | D-10, UC-10 |
| FR-36 | Never delete an invoice; support voiding instead | A voided invoice leaves working queues but remains searchable with its full history | UC-13, C-11 |

### Audit and reporting

| ID | Requirement | Acceptance criterion | Traces to |
|---|---|---|---|
| FR-37 | Record every status change with actor, timestamp, reason, and deciding rule | An invoice's full timeline is reconstructable from the history table alone | BR-05, UC-12 |
| FR-38 | Make status history immutable | No operation in the application updates or deletes a history row | BR-05, C-11 |
| FR-39 | Provide search by invoice number, vendor, and status | Any invoice is locatable in under three interactions | BR-05, UC-12 |
| FR-40 | Provide an aging report of invoices awaiting action | Invoices past their processing target are listed | BR-04 |
| FR-41 | Restrict fraud detail and override justifications by role | An AP Specialist cannot see fraud indicator detail | D-11 |

---

## Non-functional requirements

| ID | Category | Requirement | Acceptance criterion |
|---|---|---|---|
| NFR-01 | Performance | Extract and evaluate a single invoice within 60 seconds | Measured across a 50-invoice sample, 95th percentile under 60s |
| NFR-02 | Performance | Support the current volume with headroom | 400 invoices processed in a batch run without degradation |
| NFR-03 | Reliability | No invoice is lost through any failure | After a forced failure at each pipeline stage, every invoice is recoverable and in a valid state |
| NFR-04 | Reliability | Model API failures are retried, not fatal | Three retries with exponential backoff, then Needs Review with raw text preserved |
| NFR-05 | Reliability | Unreadable documents fail visibly | No invoice reaches a terminal state without either extraction or human entry |
| NFR-06 | Security | Named accounts only, no shared logins | Every action in history resolves to a single user record |
| NFR-07 | Security | Role-based access enforced server-side | Restricted actions fail when called directly, not only when hidden in the interface |
| NFR-08 | Security | Credentials and API keys never committed | No secret appears in the repository or in logs |
| NFR-09 | Auditability | Records retained for seven years | No process deletes invoice, history, or rule-evaluation records |
| NFR-10 | Auditability | Every automated decision is explainable | Each terminal state names the rule that produced it |
| NFR-11 | Usability | Review requires no switching between windows | Document and fields visible on one screen |
| NFR-12 | Usability | Error messages state what is wrong and what to do | No message consists only of a code or "invalid input" |
| NFR-13 | Maintainability | Rule changes require no code change | Thresholds and active flags are data |
| NFR-14 | Maintainability | Data flow is traceable in source | No component requires framework internals knowledge to follow |
| NFR-15 | Portability | Runs on Windows, macOS, and Linux | Setup verified on all three |
| NFR-16 | Portability | Setup completes in 15 minutes from a clean machine | Timed on a machine with only Python installed |
| NFR-17 | Observability | Every pipeline stage logs entry, exit, and failure | A failed invoice can be diagnosed from logs alone |
| NFR-18 | Data | All data in the repository is synthetic | No real vendor, employee, or financial data present |

---

## Coverage

Every business requirement is delivered by at least one functional requirement, and every functional requirement traces to a business requirement. Requirements with no test are unverified work.

| Business requirement | Delivered by |
|---|---|
| BR-01 Capture without transcription | FR-01, FR-02, FR-05–08 |
| BR-02 Reduce errors | FR-09–16 |
| BR-03 Apply policy identically | FR-17–20, FR-24 |
| BR-04 Route correctly | FR-25, FR-29, FR-30, FR-40 |
| BR-05 Attributable decisions | FR-26, FR-27, FR-37–39 |
| BR-06 Surface discounts | FR-07, FR-28 |
| BR-07 Detect duplicates | FR-04, FR-22 |
| BR-08 Detect fraud | FR-21, FR-41 |
| BR-09 Verify against PO and receiving | FR-23, FR-33 |

Test cases are written against the acceptance criteria above.
