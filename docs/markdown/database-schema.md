# Database Schema

*Wasatch Outdoor Supply Co. — invoice processing workflow*

The physical design: 18 tables, their columns, constraints, and indexes.

## Conventions

| Convention | Choice | Reason |
|---|---|---|
| Primary keys | Auto-incrementing integer | Fastest key in SQLite; no identifier overhead at this volume |
| Money | Integer, in **cents** | See below |
| Dates | Text, ISO 8601 (`YYYY-MM-DD`) | Sorts and compares correctly as text |
| Timestamps | Text, ISO 8601 in UTC | Same, with timezone ambiguity removed |
| Booleans | Integer, 0 or 1 | SQLite has no boolean type |
| Naming | Lower case with underscores, singular table names | Consistent with the data model |
| Enumerations | Constrained value lists on the column | Values are fixed by policy; a lookup table adds nothing |

### Money is stored in cents

Every monetary column holds an integer number of cents — `total_cents`, not `total`.

SQLite has no exact decimal type; a column declared as decimal is held internally as floating point, where 0.1 plus 0.2 does not equal 0.3. The approval bands turn on the difference between $10,000.00 and $10,000.01, so a one-cent rounding error routes an invoice to the wrong approver. Integers are exact: $10,000.50 is stored as 1000050. Conversion happens once, at the interface layer.

Recorded as decision D-18.

---

## Reference tables

Seeded from the ERP extract. The application reads these and does not write to them.

### department

| Column | Type | Constraints |
|---|---|---|
| id | integer | Primary key |
| code | text | Required, unique |
| name | text | Required |

### app_user

| Column | Type | Constraints |
|---|---|---|
| id | integer | Primary key |
| username | text | Required, unique |
| full_name | text | Required |
| email | text | Required |
| password_hash | text | Required — bcrypt hash, never plain text |
| role | text | Required; one of ap_specialist, ap_manager, purchasing_supervisor, department_manager, operations_director, finance_specialist, receiving_clerk, finance_director, controller, cfo |
| authority_limit_cents | integer | Empty for non-approvers |
| department_id | integer | References department |
| is_active | integer | 0 or 1, defaults to 1 |

### vendor

| Column | Type | Constraints | Serves |
|---|---|---|---|
| id | integer | Primary key | |
| vendor_code | text | Required, unique | |
| name | text | Required | |
| email | text | | Return notices (D-17) |
| address_line, city, country | text | Country defaults to US | FRD-02 address check |
| is_international | integer | 0 or 1 | PAY-02, independent of currency (D-07) |
| is_approved | integer | 0 or 1, defaults to 1 | VEN-01 |
| onboarded_on | date | Required | VEN-02, the six-month rule |
| payment_terms | text | | Overrides PAY-01 and PAY-02 |
| bank_account_hash | text | | Compared for change detection, never displayed |

### vendor_bank_change

| Column | Type | Constraints | Serves |
|---|---|---|---|
| id | integer | Primary key | |
| vendor_id | integer | Required, references vendor | |
| changed_on | date | Required | FRD-01, the 30-day window |
| note | text | | |

### contract and contract_price

| Table | Column | Type | Constraints | Serves |
|---|---|---|---|---|
| contract | id | integer | Primary key | |
| | vendor_id | integer | Required, references vendor | |
| | contract_no | text | Required, unique | |
| | starts_on, ends_on | date | Required | VEN-03 expiry |
| | is_active | integer | 0 or 1 | VEN-03 |
| contract_price | id | integer | Primary key | |
| | contract_id | integer | Required, references contract | |
| | sku | text | Required; unique per contract | |
| | description | text | | |
| | unit_price_cents | integer | Required, not negative | VAR-01 to VAR-03 |

### budget

| Column | Type | Constraints | Serves |
|---|---|---|---|
| id | integer | Primary key | |
| department_id | integer | Required, references department | |
| fiscal_year | integer | Required; unique per department | Annual periods (D-03) |
| amount_budgeted_cents | integer | Required, not negative | BUD-01 |
| amount_committed_cents | integer | Required, defaults to 0 | BUD-01; increased on approval |

### purchase_order and purchase_order_line

| Table | Column | Type | Constraints | Serves |
|---|---|---|---|---|
| purchase_order | id | integer | Primary key | |
| | po_number | text | Required, unique | MAT-01 |
| | vendor_id | integer | Required, references vendor | |
| | department_id | integer | Required, references department | Routing by department |
| | issued_on | date | Required | |
| | total_cents | integer | Required, not negative | VAR-04, VAR-07 |
| | is_approved | integer | 0 or 1 | MAT-02 |
| purchase_order_line | id | integer | Primary key | |
| | purchase_order_id | integer | Required, references purchase_order | |
| | line_number | integer | Required; unique per order | |
| | sku, description | text | Description required | |
| | quantity | real | Required, greater than zero | MAT-05 |
| | unit_price_cents | integer | Required, not negative | VAR-01 to VAR-03 |

### receiving_report and receiving_report_line

| Table | Column | Type | Constraints | Serves |
|---|---|---|---|---|
| receiving_report | id | integer | Primary key | |
| | report_number | text | Required, unique | |
| | purchase_order_id | integer | Required, references purchase_order — one order per report (D-16) | MAT-03 |
| | received_on | date | Required | VAL-05, the 180-day clock (D-02) |
| | is_partial | integer | 0 or 1 | MAT-04 |
| | has_damage | integer | 0 or 1 | MAT-07 |
| receiving_report_line | id | integer | Primary key | |
| | receiving_report_id | integer | Required, references receiving_report | |
| | line_number | integer | Required; unique per report | |
| | sku | text | | |
| | quantity_received | real | Required, not negative | MAT-05 |

### rule

| Column | Type | Constraints |
|---|---|---|
| code | text | Primary key — for example VAL-01, FRD-03 |
| category | text | Required |
| description | text | Required |
| outcome | text | Required — the state produced when the rule fires |
| stage | integer | Required, 1 to 9 |
| is_active | integer | 0 or 1, defaults to 1 — rules are deactivated, never deleted |
| parameters | text | Thresholds as JSON, for example a 2% variance limit |

---

## Operational tables

Written by the application.

### invoice

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | integer | Primary key | |
| vendor_id | integer | References vendor; may be empty | Empty until the vendor resolves; VEN-01 then denies it |
| purchase_order_id | integer | References purchase_order; may be empty | Empty is a denial under MAT-01, not a load failure |
| invoice_number | text | Required; unique together with vendor_id | Enforces DUP-01 |
| invoice_date | date | | |
| currency | text | Defaults to USD | VAL-04 |
| subtotal_cents, freight_cents, tax_cents, total_cents | integer | | VAL-02 reconciles these |
| payment_terms | text | | As printed on the invoice |
| discount_percent | real | | Parsed from the notes |
| discount_deadline | date | | Derived; drives PAY-03 |
| notes_raw | text | | Free text exactly as read |
| status | text | Required; one of the fifteen states below | |
| assigned_to | integer | References app_user | Current approver or reviewer |
| source_file | text | Required | Path to the stored document |
| received_at | timestamp | Required | FRD-07 and the processing targets |
| created_by | integer | References app_user | Enforces separation of duties |

**Permitted statuses:** received, extracting, needs_review, extraction_failed, evaluating, auto_approved, pending_approval, pending_budget, manual_review, warehouse_check, escalated, approved, denied, returned_to_vendor, voided.

### invoice_line

| Column | Type | Constraints |
|---|---|---|
| id | integer | Primary key |
| invoice_id | integer | Required, references invoice |
| line_number | integer | Required; unique per invoice |
| sku, description | text | |
| quantity | real | |
| unit_price_cents, line_total_cents, line_tax_cents | integer | |

### extracted_field

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | integer | Primary key | |
| invoice_id | integer | Required, references invoice | |
| field_name | text | Required; unique per invoice | For example `total` or `line[2].unit_price` |
| value_raw | text | | Exactly as read |
| confidence | real | Required, between 0 and 1 | Drives the review threshold (D-12) |
| source | text | Required; one of pdf_text, ocr, llm, manual | OCR values start lower |
| source_text | text | | The model's evidence, shown to reviewers |
| corrected_value | text | | |
| corrected_by | integer | References app_user | |
| corrected_at | timestamp | | |

### rule_evaluation

| Column | Type | Constraints |
|---|---|---|
| id | integer | Primary key |
| invoice_id | integer | Required, references invoice |
| rule_code | text | Required, references rule |
| result | text | Required; pass, fail, or not_applicable |
| detail | text | The human-readable reason, for example "unit price 4.1% above contract" |
| evaluated_at | timestamp | Required |

### invoice_status_history

| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | integer | Primary key | |
| invoice_id | integer | Required, references invoice | |
| from_status | text | Empty on the first row | |
| to_status | text | Required | |
| actor_id | integer | References app_user; empty for system actions | |
| acting_for_id | integer | References app_user | Set when acting under a delegation (D-09) |
| reason | text | Required on denial, rejection, and override | |
| rule_code | text | References rule | Which rule drove the change |
| occurred_at | timestamp | Required | |

### delegation

| Column | Type | Constraints |
|---|---|---|
| id | integer | Primary key |
| delegator_id | integer | Required, references app_user |
| delegate_id | integer | Required, references app_user; must differ from delegator |
| starts_on, ends_on | date | Required; end must not precede start |
| created_by | integer | Required, references app_user |

---

## Indexes

Each exists to serve a specific query.

| Index on | Query it serves |
|---|---|
| invoice (status) | Every queue view |
| invoice (assigned_to, status) | An approver's own queue |
| invoice (vendor_id, invoice_date) | Near-duplicate detection, DUP-02 |
| invoice (received_at) | Aging report and processing targets |
| invoice_line (invoice_id) | Loading an invoice with its lines |
| extracted_field (invoice_id) | The review screen |
| rule_evaluation (invoice_id) | Showing why an invoice was decided |
| invoice_status_history (invoice_id, occurred_at) | Rebuilding a timeline in order |
| purchase_order (vendor_id) | Matching an invoice to its order |
| receiving_report (purchase_order_id) | The three-way match |
| vendor_bank_change (vendor_id, changed_on) | FRD-01, the 30-day banking window |
| delegation (delegate_id, starts_on, ends_on) | Resolving who may act today |

## Append-only enforcement

The history and rule-evaluation tables are append-only. The database itself rejects any attempt to update or delete a row in either, raising an error rather than relying on the application to behave.

An audit trail the application can quietly rewrite is not an audit trail. Making this structural rather than procedural means the guarantee holds even if a future change is written carelessly.

## Reference data protection

Reference tables are protected in the repository layer: their repositories expose read methods only, and no write method exists to call. Database-level protection was considered and rejected, because the seeding script needs to write to exactly those tables and the protection would have to be removed and restored around every seed run.

`budget.amount_committed_cents` is the single exception — approving an invoice increases it. That update goes through one dedicated method and is itself recorded in history.

## Moving to PostgreSQL

Three changes: identity columns replace SQLite's integer primary keys, native date and timestamp types replace ISO text, and the rule parameters column becomes native JSON. Monetary columns stay integers — that reasoning holds regardless of engine.

Because all access runs through the data access layer, the connection string is the only application change.
