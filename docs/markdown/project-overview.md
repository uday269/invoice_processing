# Invoice Processing Workflow

*Wasatch Outdoor Supply Co. — Accounts Payable*

## The company

Wasatch Outdoor Supply Co. is a wholesale distributor of camping, climbing, and winter sports equipment. Around 200 employees, 120 active vendors, and a three-person Accounts Payable team handling about 400 vendor invoices a month.

## The problem

Every invoice is processed by hand. A clerk reads it, types the data into the accounting system, checks it against payment policy from memory, and emails whichever manager seems right for approval.

This takes about 11 minutes per invoice, produces a 6% data-entry error rate, and misses early-payment discounts on roughly one invoice in five. Volume is growing about 12% a year.

```mermaid
flowchart TD
    A[Invoice arrives] --> B[Clerk reads and types<br/>data into system]
    B --> C{Clerk recalls<br/>payment policy}
    C --> D[Clerk picks a<br/>GL account code]
    D --> E[Clerk emails a manager]
    E --> F{Manager responds?}
    F -->|No| G[Invoice sits in inbox]
    F -->|Yes| H[Payment scheduled]
    G --> E
```

**What it costs:** about $31,800 a year — clerk time ~$24,600, rework ~$2,000, missed discounts ~$2,000, late fees and one duplicate payment ~$3,200.

**Why it happens:** the payment decision process exists on paper — the Invoice Processing and Approval Policy (FIN-INV-001) — but it has never been translated into anything a system can apply. It gets applied from memory, inconsistently. The real work here is turning that policy into explicit rules; automation follows from it.

The policy is the source for every rule in this project. See [Business Rules](business-rules.md).

## What we're building

```mermaid
flowchart LR
    A[Intake<br/>email or upload] --> B[Extract<br/>read the invoice]
    B --> C[Evaluate<br/>apply the rules]
    C --> D[Route<br/>to the right approver]
    D --> E[Decide<br/>human approves]
```

A workflow that reads invoices, applies payment policy as explicit rules, and routes each one to the correct approver. A person still makes every payment decision.

## Goals

| Goal | Why |
|---|---|
| Read invoice data automatically | Clerks review instead of retyping |
| Reduce data-entry errors | 6% error rate today |
| Apply payment policy consistently | Policy is currently applied from memory |
| Route approvals automatically | 4-day average delay today |
| Track status and keep an audit trail | Nobody can currently answer "where is invoice 4471?" |
| Catch early-payment discounts | Missed on ~20% of eligible invoices |
| Catch duplicate invoices | One duplicate paid in the last 12 months |
| Screen for fraud indicators | Policy requires it; no control exists today |
| Match invoices to POs and receiving reports | Policy makes the three-way match the core approval test |

## What we are not building

- Payment execution — that stays a treasury function
- General ledger posting
- Vendor onboarding, and creating or approving purchase orders
- Creating receiving reports
- Currency conversion — non-USD invoices are detected and sent to manual review, not converted
- Processing credit memos — they're detected and sent to manual review

The system **reads** purchase orders and receiving reports to perform the three-way match. It does not create or manage them; those come from existing systems and are treated as reference data.

We are also **not** removing humans from approval, and we are **not** assuming the extraction will always be correct. The design treats extraction errors as normal and handles them with confidence scoring and human review.

## How we'll know it worked

| Measure | Today | Target |
|---|---|---|
| Clerk time per invoice | 11 min | ≤ 3 min |
| Extraction accuracy | — | ≥ 95% header fields, ≥ 90% line items |
| Errors reaching approval | 6% | ≤ 1.5% |
| Intake to approval | 4 days | ≤ 1 day |
| Early discounts captured | 80% | ≥ 95% |
| Duplicates caught | 0% | 100% exact duplicates |

Two limits that matter more than the targets above:

- **Invoices approved in violation of policy: zero.** Wrongly approving an invoice is far worse than wrongly flagging one, so the system is tuned to over-flag.
- **Invoices needing manual handling: under 20%.** If most invoices end up in the manual queue, the automation hasn't helped.

## Design principles

1. The system recommends, a person approves.
2. When the system flags an invoice, it names the rule it applied.
3. Payment rules live in one place, as data, not scattered through the code.
4. An invoice the system can't read goes to a review queue — never silently through.

## Assumptions we need to confirm

| Assumption | If it's wrong |
|---|---|
| Vendor list is accurate and complete | Vendor matching fails |
| Most invoices are text-based PDFs, not scans | Heavier OCR dependency; accuracy target at risk |
| All invoices are in USD | Needs multi-currency, which is out of scope |
| The five approval bands in the policy match actual delegated authority | Routing sends invoices to the wrong people |
| PO and receiving report data is available and reliable | The three-way match can't run, and most invoices fail |

Each of these becomes a question in the stakeholder interviews.

## Constraints

- Two weeks, one part-time developer
- No software budget — open source only
- Must run on Windows, macOS, and Linux
- Every payment decision must be traceable to a named person
- The audit trail is append-only, never edited or deleted
- Whoever enters an invoice can't be the one who approves it

## Main risks

| Risk | What we do about it |
|---|---|
| Scope grows (PO matching, multi-currency, payments) | Exclusions are written down with reasons; changes go through the sponsor |
| Two weeks isn't enough | Documentation and design finish complete; the build is a narrow slice, not full breadth |
| The model extracts a plausible but wrong number | Totals are cross-checked arithmetically; any mismatch forces human review |
| The rules we write don't match how AP actually works | Rules reviewed line by line with the AP Manager before building |
| A policy-violating invoice gets approved | Rule violations block automatic approval outright and require a documented override |

## Who's involved

| Person | Role | What they decide |
|---|---|---|
| Dana Whitcomb | Controller | Scope, approval thresholds, final acceptance |
| Marcus Ellison | AP Manager | The business rules |
| Priya Raman | AP Specialist | How the work actually gets done day to day |
| Jordan Kettles | AP Specialist | Freight and facilities vendors |
| Tom Berger | Warehouse Operations Manager | Approves freight and supply invoices |
| Lena Ortiz | Merchandising Director | Approves inventory purchases |
| Renee Cho | IT Systems Manager | Architecture and security |
| Sam Devereaux | Staff Accountant | GL account mapping |

Marcus and Priya get interviewed separately. Managers describe the process as it's supposed to work; the specialist describes what actually happens. The gap between them is usually where the useful requirements are.
