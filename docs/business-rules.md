# Business Rules

Every rule here comes from the Invoice Processing and Approval Policy (FIN-INV-001). Each one is written so it can be tested — a rule you can't write a test for isn't finished.

Rules carry IDs because code and tests need to reference them. When the system flags an invoice it names the rule, and when a rule changes we can find everything that depends on it.

## Decision outcomes

An invoice ends in exactly one of these states:

| Outcome | Meaning |
|---|---|
| Auto-Approve | Cleared without human review |
| Approve | Sent to the required approver, who approved it |
| Manual Review | Routed to a Finance Specialist |
| Pending Approval | Waiting on the required manager |
| Pending Budget Approval | Held until budget is confirmed |
| Warehouse Investigation | Quantity discrepancy, sent to Receiving |
| Return to Vendor | Missing information, sent back |
| Escalate to Finance Director | Fraud indicator present |
| Deny | Policy violation, will not be paid |

## Order of evaluation

Order matters. An invoice can trip several rules at once, and the first stage that fires wins.

```mermaid
flowchart TD
    A[1. Completeness] --> B[2. Duplicate check]
    B --> C[3. Fraud screening]
    C --> D[4. Vendor approval]
    D --> E[5. PO and receiving match]
    E --> F[6. Price and quantity variance]
    F --> G[7. Budget check]
    G --> H[8. Auto-approval test]
    H --> I[9. Approval routing]
```

Fraud screening sits at stage 3, before anything that could approve an invoice. A $400 invoice that qualifies for auto-approval but shows changed banking details must never slip through on the amount alone.

## 1. Completeness

| ID | Rule | Outcome |
|---|---|---|
| VAL-01 | Every invoice must carry vendor name, vendor ID, invoice number, invoice date, PO number, item descriptions, quantity shipped, unit price, extended total, freight charges, and payment terms. SKU and tax are required only where applicable. | Return to Vendor |
| VAL-02 | Line extended totals plus freight plus tax must equal the invoice total, within $0.01 | Manual Review |
| VAL-03 | Invoice date must not be in the future | Manual Review |
| VAL-04 | Currency must be USD | Manual Review |
| VAL-05 | Invoice submitted more than 180 days after shipment | Deny |

VAL-02 is the main defence against a bad extraction. If the numbers we read don't add up, we don't trust any of them.

## 2. Duplicates

| ID | Rule | Outcome |
|---|---|---|
| DUP-01 | Vendor ID plus invoice number already exists in the system | Deny |
| DUP-02 | Same vendor, same total, invoice date within 7 days, different invoice number | Manual Review |

## 3. Fraud screening

Any of these routes the invoice to the Finance Director before payment.

| ID | Rule | Outcome |
|---|---|---|
| FRD-01 | Vendor banking details changed within the last 30 days | Escalate |
| FRD-02 | Invoice address doesn't match the vendor master record | Escalate |
| FRD-03 | Three or more invoices from one vendor within 30 days, each within 10% below an approval threshold | Escalate |
| FRD-04 | Invoice total is a round number with no supporting line detail | Escalate |
| FRD-05 | Unit price more than 25% above the same item's last purchase | Escalate |
| FRD-06 | Invoice notes request rush payment or wire transfer | Escalate |
| FRD-07 | Invoice received outside business hours or on a weekend | Flag only |

FRD-03 and FRD-05 need thresholds the policy doesn't specify. The numbers above are proposals — see open questions.

## 4. Vendor

| ID | Rule | Outcome |
|---|---|---|
| VEN-01 | Vendor not on the approved vendor list | Deny |
| VEN-02 | Vendor added less than 6 months ago | Manual Review |
| VEN-03 | Vendor contract expired or invalid | Deny |

## 5. Purchase order and receiving match

| ID | Rule | Outcome |
|---|---|---|
| MAT-01 | No PO number, or PO not found | Deny |
| MAT-02 | PO exists but is not approved | Deny |
| MAT-03 | No receiving report — goods not confirmed received | Deny |
| MAT-04 | Receiving report shows partial shipment | Manual Review |
| MAT-05 | Invoiced quantity exceeds received quantity | Warehouse Investigation |
| MAT-06 | Invoice references more than one PO | Manual Review |
| MAT-07 | Receiving report notes damaged goods | Manual Review |
| MAT-08 | Purchase was not authorised against any PO or contract | Deny |

## 6. Price and quantity variance

| ID | Rule | Outcome |
|---|---|---|
| VAR-01 | Unit price variance below 2% against PO or contract | Pass |
| VAR-02 | Unit price variance between 2% and 5% | Manual Review |
| VAR-03 | Unit price variance above 5% | Deny |
| VAR-04 | Invoice total more than 5% above the PO total | Deny |
| VAR-05 | Freight charges exceed the purchase agreement | Manual Review |
| VAR-06 | Credit memo included on the invoice | Manual Review |

## 7. Budget

| ID | Rule | Outcome |
|---|---|---|
| BUD-01 | Purchasing department budget insufficient for the invoice total | Pending Budget Approval |

## 8. Auto-approval

| ID | Rule | Outcome |
|---|---|---|
| AUTO-01 | All of: total under $1,000 · approved vendor · three-way match successful · price variance under 2% · quantity matches receiving · no duplicate · budget available · no rule violation · no fraud flag | Auto-Approve |

Everything else goes to a human.

## 9. Approval routing

| ID | Invoice total | Approver |
|---|---|---|
| APR-01 | Under $2,500 | Purchasing Supervisor |
| APR-02 | $2,500 – $10,000 | Department Manager |
| APR-03 | $10,001 – $50,000 | Operations Director |
| APR-04 | $50,001 – $100,000 | Finance Director |
| APR-05 | Over $100,000 | Chief Financial Officer |
| APR-06 | Required approver has not responded | Pending Approval |
| APR-07 | The person who entered the invoice cannot be the approver | Reassign to next approver |

## 10. Payment terms

| ID | Rule | Action |
|---|---|---|
| PAY-01 | Domestic vendor, no negotiated terms | Net 30 |
| PAY-02 | International vendor, no negotiated terms | Net 45 |
| PAY-03 | Invoice notes offer an early-payment discount | Flag the discount deadline and surface it to the approver |
| PAY-04 | Negotiated terms exist on the vendor record | Negotiated terms override PAY-01 and PAY-02 |

PAY-03 is where the discount capture goal is met. The system reads the terms out of the free-text notes and puts a deadline in front of whoever approves.

## 11. Exceptions

| ID | Rule | Outcome |
|---|---|---|
| EXC-01 | Any denied invoice may be overridden with written CFO approval | Approve, with the override recorded in the audit trail |

Overrides are logged with who, when, and why. Nothing is ever silently reversed.

## 12. Processing targets

| Activity | Target |
|---|---|
| Invoice recorded | 1 business day |
| Three-way match complete | 2 business days |
| Department approval | 3 business days |
| Exception review | 5 business days |

Records are retained for seven years.

## Open questions for the professor

The policy is clear on most things. These need a decision before we build:

| # | Issue |
|---|---|
| 1 | The approval table jumps from "$2,500–$10,000" to "$10,001–$50,000". An invoice for $10,000.50 has no approver. Should band 2 read "$2,500–$10,000.99", or should band 3 start at $10,000.01? |
| 2 | Denial requires an invoice more than 180 days after **shipment**, but shipment date isn't in the required-fields list. Do we take it from the receiving report, or add it as a required field? |
| 3 | Variance rules cover invoices priced *above* the PO. What happens when a vendor bills 10% *under* the PO — approve, or flag it? |
| 4 | Fraud rule FRD-03 says "multiple invoices just below approval limits" without defining "multiple", "just below", or the time window. I've proposed 3 invoices, within 10%, over 30 days. |
| 5 | Auto-approval covers invoices under $1,000, which also fall in the Purchasing Supervisor band. Does auto-approval skip the supervisor entirely, or notify them after the fact? |
| 6 | Budget availability requires a budget balance per department. Where does that data come from? |
| 7 | Foreign currency invoices go to manual review, but the policy also sets Net 45 for international suppliers. Are international vendors always foreign currency, or can they bill in USD? |
