# Data Model

*Wasatch Outdoor Supply Co. — invoice processing workflow*

The rules decide what data we need. Every table here exists because some rule can't run without it.

## Entities

| Entity | Why it exists | Who owns it |
|---|---|---|
| `vendor` | Approved vendor list, banking, terms, contact email, international flag | Reference data |
| `vendor_bank_change` | Detect recent banking changes (FRD-01) | Written by us |
| `contract` | Contract validity and expiry (VEN-03) | Reference data |
| `contract_price` | Contracted unit prices for variance checks (VAR-01–03) | Reference data |
| `department` | Owns budgets and approvers | Reference data |
| `budget` | Budget availability per department per fiscal year (BUD-01, D-03) | Reference data |
| `app_user` | Approvers and AP staff, with roles | Reference data |
| `purchase_order` / `purchase_order_line` | One leg of the three-way match (MAT-01, MAT-02) | Reference data |
| `receiving_report` / `receiving_report_line` | Second leg of the match (MAT-03–05, MAT-07) | Reference data |
| `invoice` / `invoice_line` | The document being processed | Written by us |
| `extracted_field` | What we read, and how confident we were | Written by us |
| `rule` | The rules catalog, stored as data | Reference data |
| `rule_evaluation` | Which rules fired on which invoice | Written by us |
| `invoice_status_history` | Append-only record of every state change and decision | Written by us |
| `delegation` | Dated transfer of approval authority (D-09) | Written by us |

**Reference data** comes from existing systems. We read it, seed it, and never write to it. That's what keeps PO and receiving management out of scope while still letting the three-way match run.

## Relationships

```mermaid
erDiagram
    VENDOR ||--o{ INVOICE : submits
    VENDOR ||--o{ PURCHASE_ORDER : receives
    VENDOR ||--o{ CONTRACT : has
    VENDOR ||--o{ VENDOR_BANK_CHANGE : logs
    CONTRACT ||--o{ CONTRACT_PRICE : sets

    DEPARTMENT ||--o{ PURCHASE_ORDER : raises
    DEPARTMENT ||--o{ BUDGET : holds
    DEPARTMENT ||--o{ APP_USER : employs

    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_LINE : contains
    PURCHASE_ORDER ||--o{ RECEIVING_REPORT : fulfilled_by
    PURCHASE_ORDER ||--o{ INVOICE : billed_by
    RECEIVING_REPORT ||--o{ RECEIVING_REPORT_LINE : contains

    INVOICE ||--o{ INVOICE_LINE : contains
    INVOICE ||--o{ EXTRACTED_FIELD : produced
    INVOICE ||--o{ RULE_EVALUATION : evaluated_by
    INVOICE ||--o{ INVOICE_STATUS_HISTORY : tracked_by
    RULE ||--o{ RULE_EVALUATION : applied_in
    APP_USER ||--o{ INVOICE_STATUS_HISTORY : acted
```

The three-way match is the triangle in the middle: an invoice points at a PO, and a receiving report points at the same PO. Matching means comparing the three sets of lines.

## Key tables

### invoice

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `vendor_id` | integer | FK, nullable until the vendor is resolved |
| `purchase_order_id` | integer | FK, nullable — a missing PO is a denial, not a load failure |
| `invoice_number` | text | Unique with `vendor_id` (DUP-01) |
| `invoice_date` | date | |
| `currency` | text | Non-USD routes to manual review (VAL-04) |
| `subtotal_cents`, `freight_cents`, `tax_cents`, `total_cents` | integer | Cents, not decimal (D-18); VAL-02 checks these add up |
| `payment_terms` | text | As printed on the invoice |
| `discount_terms` | text | Parsed from the notes (PAY-03) |
| `discount_deadline` | date | Derived; drives the discount goal |
| `notes_raw` | text | The free text as read, kept verbatim |
| `status` | text | Current state; history lives elsewhere |
| `source_file` | text | Path to the original PDF |
| `received_at` | timestamp | Drives FRD-07 and the processing targets |

`vendor_id` and `purchase_order_id` are nullable on purpose. An invoice naming a vendor we don't recognise still has to be stored — it gets denied by VEN-01, and you can't deny a record you refused to save.

### invoice_line

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `invoice_id` | integer | FK |
| `line_number` | integer | |
| `description` | text | |
| `sku` | text | Nullable |
| `quantity` | real | Compared to receiving (MAT-05) |
| `unit_price_cents` | integer | Cents (D-18); compared to contract price (VAR-01–03) |
| `line_total_cents` | integer | Cents (D-18) |
| `line_tax_cents` | integer | Cents (D-18) |

### extracted_field

Every value we read, with a confidence score. This is what separates "the system read $18,450" from "the system is fairly sure it read $18,450".

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `invoice_id` | integer | FK |
| `field_name` | text | e.g. `total`, `line[2].unit_price` |
| `value_raw` | text | Exactly as read |
| `confidence` | real | 0.00–1.00 |
| `source` | text | `pdf_text`, `ocr`, or `llm` |
| `reviewed_by` | integer | FK to `app_user`, set if a human corrected it |
| `corrected_value` | text | Nullable |

Low-confidence fields send the invoice to the review queue. The corrections are also the training signal if this is ever improved.

### rule

The rules catalog lives in the database, not scattered through the code.

| Column | Type | Notes |
|---|---|---|
| `code` | text | `VAL-01`, `FRD-03`, etc. Primary key |
| `category` | text | Completeness, fraud, matching, and so on |
| `description` | text | Plain-language statement |
| `outcome` | text | What happens when it fires |
| `stage` | integer | 1–9, the evaluation order |
| `active` | boolean | Rules are switched off, never deleted |
| `parameters` | json | Thresholds like `{"variance_pct": 2}` |

Thresholds live in `parameters` so changing the auto-approval limit from $1,000 to $1,500 is a data edit, not a code change.

### rule_evaluation

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `invoice_id` | integer | FK |
| `rule_code` | text | FK |
| `result` | text | `pass`, `fail`, `not_applicable` |
| `detail` | text | Why — e.g. "unit price 4.1% above contract" |
| `evaluated_at` | timestamp | |

Every invoice gets a row per active rule. That's what lets the system name the rule when it flags something, and it's the evidence an auditor asks for.

### invoice_status_history

Append-only. Rows are inserted, never updated or deleted.

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `invoice_id` | integer | FK |
| `from_status` | text | Nullable on the first row |
| `to_status` | text | |
| `actor_id` | integer | FK to `app_user`, null for system actions |
| `reason` | text | Required on denial, override, and rejection |
| `rule_code` | text | Nullable — which rule drove the change |
| `occurred_at` | timestamp | |

This one table answers "where is invoice 4471 and who touched it", satisfies the seven-year retention requirement, and enforces the rule that every payment decision traces to a named person.

## Design decisions

**Status is stored twice.** `invoice.status` holds the current state for fast queries; `invoice_status_history` holds how it got there. Duplication is deliberate — deriving current status from history on every screen is slow and error-prone.

**Approvals aren't a separate table.** An approval is a status change with a person attached, so it's a row in the history like any other. One place to look for anything that happened to an invoice.

**Confidence is per field, not per invoice.** An invoice can have a perfectly clear total and an unreadable line item. A single invoice-level score would hide that.

**Reference tables are seeded, not managed.** No screens to create vendors, POs, or receiving reports. They arrive as data.

## Decisions reflected here

| Decision | Effect on the model |
|---|---|
| D-02 | `shipment_date` removed from `invoice`; the 180-day clock runs from `receiving_report.received_date` |
| D-03 | `budget` holds department, fiscal year, amount budgeted, amount committed |
| D-07 | `vendor.is_international` and `invoice.currency` are separate columns |
| D-16 | One purchase order per receiving report |
| D-17 | `vendor.email` added for return notices |
| D-18 | All monetary columns are integers holding cents |

Full reasoning in [Design Decisions](design-decisions.md).
