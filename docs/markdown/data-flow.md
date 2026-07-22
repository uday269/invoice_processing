# Context and Data Flow

*Wasatch Outdoor Supply Co. — invoice processing workflow*

Two views of the same system. The context diagram shows what the system exchanges with the outside world. The data flow diagram opens it up and shows the processes and stores inside.

## Context diagram

![](../diagrams/context-diagram.png)

The whole system is a single process. Everything around it is external — either a person, another system, or a service we call.

| External entity | Sends to the system | Receives from the system |
|---|---|---|
| Vendor | Invoice document | Return notice listing missing information |
| ERP system | Vendor master, purchase orders, receiving reports, budgets, contracts | Nothing — the integration is read-only |
| LLM service | Structured fields extracted from invoice text | Invoice text and an output schema |
| AP Specialist | Uploads, field corrections, searches | Review queue, invoice status, audit history |
| Approvers | Approve and reject decisions with reasons | Approval queue with rule findings and discount deadlines |
| Receiving Clerk | Confirmation or correction of delivered quantities | Quantity discrepancies with invoice and receiving lines compared |

Two things worth noting.

**The ERP arrow points one way.** We read purchase orders, receiving reports, and vendor data; we never write back. That single decision is what keeps procurement and receiving management out of scope while still allowing the three-way match to run.

**The LLM is an external service, not a component.** It sits outside the boundary because it is a third-party dependency that can be unavailable, rate-limited, or replaced. Treating it as external forces the design to handle its failure rather than assume it.

## Data flow diagram — level 1

![](../diagrams/dfd-level1.png)

Five processes and four stores.

| Process | What it does |
|---|---|
| 1.0 Capture invoice | Accepts uploads and monitored-folder files, creates the invoice record |
| 2.0 Extract data | Reads the document, calls the LLM, validates, scores confidence |
| 3.0 Evaluate rules | Runs the nine rule stages in order and produces one outcome |
| 4.0 Route and approve | Assigns the approver, records the human decision |
| 5.0 Report and audit | Answers status queries and produces the aging report |

| Store | Holds | Written by | Read by |
|---|---|---|---|
| D1 Invoices | Invoice headers, lines, extracted fields and confidence | 1.0, 2.0 | 2.0, 3.0, 4.0, 5.0 |
| D2 Reference data | Vendors, purchase orders, receiving reports, contracts, budgets | Nothing — seeded from the ERP | 3.0 |
| D3 Rules | Rule definitions, thresholds, active flags | Nothing at runtime | 3.0 |
| D4 Audit history | Every status change, rule result, and decision | 3.0, 4.0 | 5.0 |

D2 and D3 have no runtime writers. Reference data comes from the ERP, and rules are configuration. If the system could write to either, policy and the records it is checked against would both be editable by the thing being audited.

D4 is append-only. Nothing in the application updates or deletes a row.

## Data flows

| Flow | From | To | Contents |
|---|---|---|---|
| Invoice document | Vendor | 1.0 | PDF or image file |
| Invoice record | 1.0 | D1 | Vendor reference, file path, received timestamp, status |
| Invoice text | 2.0 | LLM service | Raw text plus output schema |
| Structured fields | LLM service | 2.0 | Header fields, line items, parsed notes, source text |
| Extracted fields | 2.0 | D1 | Values, confidence scores, source text |
| Reference lookups | 3.0 | D2 | Vendor, PO, receiving report, contract price, budget |
| Rule definitions | D3 | 3.0 | Active rules with thresholds, in stage order |
| Rule results | 3.0 | D4 | Pass, fail, or not applicable, with a reason per rule |
| Approval assignment | 3.0 | 4.0 | Outcome state and the assigned approver |
| Approval queue | 4.0 | Approvers | Invoice, extracted data, rule findings, discount deadline |
| Decision | Approvers | 4.0 | Approve or reject, with a reason |
| Decision record | 4.0 | D4 | Actor, timestamp, outcome, reason |
| Status query | AP staff | 5.0 | Invoice number, vendor, or status |
| Status and history | 5.0 | AP staff | Current state and full timeline |
| Return notice | 1.0 via 4.0 | Vendor | List of missing required fields |

## Why there is no level 2

A level 2 diagram would decompose process 3.0 into its nine rule stages. That decomposition already exists, in more useful form, as the evaluation order diagram and the rules catalog. Redrawing it as a DFD would restate the same thing in a notation that carries less detail.
