# Requirements Traceability Matrix

*Wasatch Outdoor Supply Co. — invoice processing workflow*

One grid tying the whole project together. Read a row left to right: a business need, the functional requirement that delivers it, the use case that describes it, the rule that encodes it, and the test that proves it. A requirement with no test is unverified work; a test with no requirement is untraced effort. This matrix exists to show neither happens.

The identifiers live in their own documents — [requirements](../../docs/markdown/requirements.md), [use cases](../../docs/markdown/use-cases.md), [business rules](../../docs/markdown/business-rules.md), [test cases](test-cases.md). This is the map between them.

---

## Business requirement coverage

Every business requirement is delivered by at least one functional requirement.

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

---

## Functional traceability

Forty-one functional requirements, each traced up to a business requirement and use case and down to the rule and test that verify it. A dash means the link does not apply at that level — an intake requirement has no business rule, an audit requirement no policy rule.

| FR | What it does | Delivers | Use case | Rule | Test |
|---|---|---|---|---|---|
| FR-01 | Accept invoice upload | BR-01 | UC-01 | — | TC-01 |
| FR-02 | Monitored-folder intake | BR-01 | UC-02 | — | TC-79, TC-80 |
| FR-03 | Reject unsupported files | — | UC-02 | — | TC-79 |
| FR-04 | Never ingest a file twice | BR-07 | UC-02 | — | TC-80 |
| FR-05 | Read header fields | BR-01 | UC-03 | — | TC-02 |
| FR-06 | Read line items | BR-01 | UC-03 | — | TC-04 |
| FR-07 | Read notes and discount terms | BR-06 | UC-03 | PAY-03 | TC-41 |
| FR-08 | OCR scanned invoices | BR-01 | UC-03 | — | TC-03 |
| FR-09 | Store source text per field | BR-02 | UC-04 | — | TC-02 |
| FR-10 | Score confidence per field | BR-02 | UC-04 | — | TC-09, TC-10, TC-11 |
| FR-11 | Validate figures reconcile | BR-02 | UC-03 | VAL-02 | TC-05, TC-06 |
| FR-12 | Route low-confidence to review | BR-02 | UC-04 | — | TC-10, TC-11, TC-12 |
| FR-13 | Document beside fields | BR-02 | UC-04 | — | TC-12 |
| FR-14 | Highlight low-confidence fields | BR-02 | UC-04 | — | TC-10 |
| FR-15 | Correct any field | — | UC-04 | — | TC-13 |
| FR-16 | Preserve original and correction | BR-02, BR-05 | UC-04 | — | TC-12 |
| FR-17 | Evaluate against all active rules | BR-03 | UC-05 | all | TC-15 |
| FR-18 | Evaluate in stage order | BR-03 | UC-05 | — | TC-57, TC-64 |
| FR-19 | Record a human-readable reason | BR-03, BR-05 | UC-05 | — | TC-24, TC-78 |
| FR-20 | Store rules and thresholds as data | BR-03 | UC-05 | — | TC-81 |
| FR-21 | Block fraud-flagged approval | BR-08 | UC-05 | FRD-01–07 | TC-17, TC-64 |
| FR-22 | Detect duplicate invoices | BR-07 | UC-05 | DUP-01, DUP-02 | TC-57–59 |
| FR-23 | Match PO and receiving report | BR-09 | UC-05, UC-08 | MAT-01–03 | TC-69–71 |
| FR-24 | Auto-approve on every AUTO-01 condition | BR-03 | UC-05 | AUTO-01 | TC-15–18 |
| FR-25 | Assign approver by amount band | BR-04 | UC-05, UC-06 | APR-01–05 | TC-45–49 |
| FR-26 | Prevent entering user from approving | BR-05 | UC-06 | APR-07 | TC-51 |
| FR-27 | Require a reason on rejection | BR-05 | UC-06 | — | TC-82 |
| FR-28 | Show the discount deadline | BR-06 | UC-06 | PAY-03 | TC-42 |
| FR-29 | Remind after 3 business days | BR-04 | UC-06 | APR-08 | TC-55 |
| FR-30 | Escalate after 5 business days | BR-04 | UC-06 | APR-09 | TC-55 |
| FR-31 | Support dated delegation | — | UC-06 | APR-10 | TC-52 |
| FR-32 | Queue manual review with the rule | — | UC-07 | — | TC-73 |
| FR-33 | Route quantity discrepancies to Receiving | BR-09 | UC-08 | MAT-05 | TC-72 |
| FR-34 | Return incomplete invoices to the vendor | — | UC-11 | VAL-01 | TC-30–32 |
| FR-35 | CFO-only override of a denial | — | UC-10 | EXC-01 | TC-39, TC-40 |
| FR-36 | Void, never delete | — | UC-13 | — | TC-83 |
| FR-37 | Record every status change | BR-05 | UC-12 | — | TC-53, TC-54 |
| FR-38 | Keep history immutable | BR-05 | UC-12 | — | TC-54 |
| FR-39 | Search by number, vendor, status | BR-05 | UC-12 | — | TC-53 |
| FR-40 | Provide an aging report | BR-04 | UC-12 | — | TC-84 |
| FR-41 | Restrict fraud detail by role | — | UC-12 | — | TC-56, TC-68 |

---

## Non-functional verification

Non-functional requirements are verified by measurement or inspection rather than a scenario, so each names how it is checked rather than a test case.

| NFR | Category | Verified by |
|---|---|---|
| NFR-01 | Performance | 50-invoice timing run, 95th percentile under 60 s |
| NFR-02 | Performance | Batch run of 400 invoices without degradation |
| NFR-03 | Reliability | Forced-failure run at each stage; no invoice lost (supports TC-06, TC-11) |
| NFR-04 | Reliability | Model-failure injection; three retries then Needs Review |
| NFR-05 | Reliability | Unreadable-document run ends visibly, never silently (TC-06, TC-11) |
| NFR-06 | Security | Every history row resolves to one named user |
| NFR-07 | Security | Direct API call to a restricted route refused (TC-40) |
| NFR-08 | Security | Repository and log scan finds no secret |
| NFR-09 | Auditability | No operation deletes an invoice, history, or evaluation row (TC-54) |
| NFR-10 | Auditability | Every terminal state names its rule (TC-24, TC-78) |
| NFR-11 | Usability | Document and fields on one screen (TC-12) |
| NFR-12 | Usability | Error messages state cause and remedy (TC-14) |
| NFR-13 | Maintainability | Threshold change is a data edit (TC-81) |
| NFR-14 | Maintainability | Source review confirms traceable data flow |
| NFR-15 | Portability | Setup verified on Windows, macOS, Linux |
| NFR-16 | Portability | Clean-machine setup timed under 15 minutes |
| NFR-17 | Observability | Each stage logs entry, exit, and failure |
| NFR-18 | Data | Repository scan finds only synthetic data |

---

## Rule coverage

Every rule family fires in at least one test, and each headline case is armed by a scenario invoice.

| Rule family | Rules | Tests | Scenario |
|---|---|---|---|
| Completeness | VAL-01 | TC-29–32 | INV-2615 |
| Reconciliation | VAL-02, VAL-03 | TC-05, TC-06, TC-08 | clean vs. mismatched |
| Currency | VAL-04 | TC-07 | INV-2610 |
| Duplicates | DUP-01, DUP-02 | TC-57–60 | INV-2608 |
| Fraud | FRD-01–07 | TC-61–68 | INV-2612, INV-2613 |
| Vendor | VEN-01–03 | TC-25–28 | — |
| Match | MAT-01–08 | TC-69–78 | INV-2607, INV-2609 |
| Variance | VAR-01–07 | TC-19–24 | INV-2611 |
| Budget | BUD-01 | TC-37, TC-38 | INV-2616 |
| Auto-approval | AUTO-01 | TC-15–18 | INV-2601 |
| Routing | APR-01–10 | TC-45–52, TC-55 | INV-2602–2606 |
| Payment terms | PAY-01–05 | TC-33–36, TC-41–44 | INV-2603 |
| Exceptions | EXC-01 | TC-39, TC-40 | — |

---

## Coverage note

Building this matrix surfaced four functional requirements — FR-20, FR-27, FR-36, and FR-40 — that the original eighty cases covered only indirectly. Rather than accept a gap between what the system must do and what the tests prove, four cases (TC-81 to TC-84) were added to close them. Every functional requirement now traces to a specific test, and every business requirement traces through to at least one. That closure is the matrix earning its place: without it, the gaps would have surfaced during a demonstration instead of before one.
