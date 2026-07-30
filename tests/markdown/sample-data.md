# Sample Data

*Wasatch Outdoor Supply Co. — invoice processing workflow*

The synthetic dataset the system is seeded, tested, and demonstrated with. Every record is fictional. Two parts: the **reference data** that arrives from the ERP and is never written to, and the **invoice scenarios** the system processes. Each scenario is built to trigger one specific rule, so a passing test proves that rule works.

Amounts are shown in dollars for readability. The seed stores every monetary value as integer cents (D-18). Dates are ISO 8601; the scenarios are dated in July 2026 so the 30-day fraud and processing-target windows behave as they would in production.

---

## Reference data

### Users and authority

The approval bands (APR-01–05) are defined by role. Named employees hold those roles; where a band role had no matching stakeholder, an employee was added. Each approver's authority limit equals their band ceiling — the role permits approval, the limit decides which invoices.

| Name | Username | Role | Authority limit | Department |
|---|---|---|---|---|
| Priya Raman | praman | AP Specialist | — | Accounts Payable |
| Jordan Kettles | jkettles | AP Specialist | — | Accounts Payable |
| Marcus Ellison | mellison | AP Manager | — | Accounts Payable |
| Sam Devereaux | sdevereaux | Finance Specialist | — | Finance |
| Owen Marsh | omarsh | Receiving Clerk | — | Warehouse |
| Nathan Foss | nfoss | Purchasing Supervisor | $2,499.99 | Purchasing |
| Tom Berger | tberger | Department Manager | $10,000.00 | Warehouse & Facilities |
| Lena Ortiz | lortiz | Department Manager | $10,000.00 | Merchandising |
| Karen Vasquez | kvasquez | Operations Director | $50,000.00 | Operations |
| David Ashby | dashby | Finance Director | $100,000.00 | Finance |
| Grace Lindberg | glindberg | CFO | unlimited | Executive |
| Dana Whitcomb | dwhitcomb | Controller | — | Finance |

The CFO holds the sole override authority (EXC-01). The Controller has read access to everything plus the aging report, but does not sit in an approval band. Passwords are seeded as bcrypt hashes of a shared development value documented only in `.env.example` — never a real credential.

### Departments and budgets

Fiscal year is the 2026 calendar year (D-03). BUD-01 passes when *budgeted − committed ≥ invoice total*.

| Department | Budgeted | Committed | Available |
|---|---|---|---|
| Merchandising | $2,400,000 | $1,180,000 | $1,220,000 |
| Warehouse & Facilities | $600,000 | $410,000 | $190,000 |
| Operations | $300,000 | $295,000 | $5,000 |

Operations is deliberately near-exhausted so a mid-sized invoice against it fails BUD-01.

### Vendors

Ten approved vendors covering the item categories in policy FIN-INV-001.

| Vendor ID | Name | Type | Terms | Contact |
|---|---|---|---|---|
| V-1001 | Alpine Peak Equipment | Domestic | Net 30 | ap@alpinepeak.example |
| V-1002 | Summit Outdoor Imports | International | Net 45 | billing@summitimports.example |
| V-1003 | Mountain Trail Gear | Domestic | 2/10 Net 30 | accounts@mountaintrail.example |
| V-1004 | Cascade Rope & Hardware | Domestic | Net 30 | ar@cascaderope.example |
| V-1005 | Glacier Gear Co. | Domestic | Net 30 | invoices@glaciergear.example |
| V-1006 | Nordic Ski Supply | International | Net 45 | export@nordicski.example |
| V-1007 | Basecamp Textiles | International | Net 45 | finance@basecamptextiles.example |
| V-1008 | Wasatch Freight Lines | Domestic | Net 30 | billing@wasatchfreight.example |
| V-1009 | Redrock Fixtures & Supply | Domestic | Net 30 | ap@redrockfixtures.example |
| V-1010 | Timberline Packs | Domestic | Net 30 | accounts@timberlinepacks.example |

Mountain Trail Gear carries a negotiated **2/10 Net 30** early-payment discount (2% off if paid within 10 days), which arms the discount-capture scenario (PAY-03). Basecamp Textiles has a recent banking change, below, which arms the banking-fraud scenario (FRD-01).

### Vendor banking change

One row, to trigger FRD-01 (banking changed within 30 days of an invoice).

| Vendor | Changed on | Field |
|---|---|---|
| V-1007 Basecamp Textiles | 2026-07-10 | Bank account number |

### Contracts and contract prices

Contracted unit prices back the variance checks (VAR-01–03). A representative sample:

| Vendor | SKU | Item | Contract unit price |
|---|---|---|---|
| V-1001 | TNT-4P | 4-person tent | $123.00 |
| V-1003 | SNW-25 | 25" snowshoe pair | $89.00 |
| V-1004 | ROP-60 | 60 m dynamic rope | $145.00 |
| V-1005 | AXE-STD | Standard ice axe | $78.00 |
| V-1009 | FIX-SHELF | Steel shelving unit | $210.00 |

### Purchase orders and receiving reports

Each PO has a matching receiving report unless a scenario needs otherwise. Summary — line detail is generated with the invoice PDFs so the three-way match reconciles exactly.

| PO | Vendor | Department | PO total | Receiving report | Received |
|---|---|---|---|---|---|
| PO-8801 | V-1001 Alpine Peak | Merchandising | $780.00 | RR-8801 | Full |
| PO-8802 | V-1001 Alpine Peak | Merchandising | $18,450.00 | RR-8802 | Full |
| PO-8803 | V-1003 Mountain Trail | Merchandising | $8,250.00 | RR-8803 | Full |
| PO-8804 | V-1004 Cascade Rope | Merchandising | $1,850.00 | RR-8804 | Full |
| PO-8805 | V-1005 Glacier Gear | Merchandising | $72,000.00 | RR-8805 | Full |
| PO-8806 | V-1006 Nordic Ski | Merchandising | $128,000.00 | RR-8806 | Full |
| PO-8807 | V-1005 Glacier Gear | Merchandising | $4,200.00 | RR-8807 | Full |
| PO-8808 | V-1007 Basecamp Textiles | Merchandising | $6,400.00 | RR-8808 | Full |
| PO-8809 | V-1009 Redrock Fixtures | Warehouse & Facilities | $9,400.00 | RR-8809 | Full |
| PO-8810 | V-1009 Redrock Fixtures | Warehouse & Facilities | $9,600.00 | RR-8810 | Full |
| PO-8811 | V-1009 Redrock Fixtures | Warehouse & Facilities | $9,800.00 | RR-8811 | Full |
| PO-8812 | V-1008 Wasatch Freight | Operations | $9,500.00 | RR-8812 | Full |
| PO-8813 | V-1003 Mountain Trail | Merchandising | $8,250.00 | RR-8813 | Full |
| PO-8814 | V-1006 Nordic Ski | Merchandising | $5,900.00 | RR-8814 | Full |
| PO-8815 | V-1010 Timberline Packs | Merchandising | $2,100.00 | RR-8815 | Full |

Each scenario invoice references a purchase order as follows. INV-2607 (no PO) and INV-2615 (PO omitted) deliberately reference none; INV-2608 reuses INV-2604's PO because it is the same invoice resubmitted.

| Invoice | PO | Invoice | PO |
|---|---|---|---|
| INV-2601 | PO-8801 | INV-2609 | PO-8813 |
| INV-2602 | PO-8804 | INV-2610 | PO-8814 |
| INV-2603 | PO-8803 | INV-2611 | PO-8807 |
| INV-2604 | PO-8802 | INV-2612 | PO-8808 |
| INV-2605 | PO-8805 | INV-2613 | PO-8809 |
| INV-2606 | PO-8806 | INV-2614 | PO-8815 |
| INV-2607 | none | INV-2615 | none |
| INV-2608 | PO-8802 | INV-2616 | PO-8812 |

---

## Invoice scenarios

Sixteen invoices, each engineered to reach one terminal outcome by triggering one rule. Together they exercise every outcome state and every rule family. The final column ties each to its reserved test-case range.

| # | Invoice | Vendor | Total | Designed outcome | Rule that fires | Tests |
|---|---|---|---|---|---|---|
| 1 | INV-2601 | Alpine Peak | $780.00 | **Auto-Approve** | AUTO-01 (all conditions clean) | TC-15–18 |
| 2 | INV-2602 | Cascade Rope | $1,850.00 | Approved — Band 1 | APR-01 → Purchasing Supervisor | TC-45 |
| 3 | INV-2603 | Mountain Trail | $8,250.00 | Approved — Band 2 | APR-02 → Department Manager | TC-46, TC-41–44 |
| 4 | INV-2604 | Alpine Peak | $18,450.00 | Approved — Band 3 | APR-03 → Operations Director | TC-47 |
| 5 | INV-2605 | Glacier Gear | $72,000.00 | Approved — Band 4 | APR-04 → Finance Director | TC-48 |
| 6 | INV-2606 | Nordic Ski | $128,000.00 | Approved — Band 5 | APR-05 → CFO | TC-49 |
| 7 | INV-2607 | Summit Imports | $12,900.00 | **Denied** | MAT-01 (no purchase order) | TC-69–70 |
| 8 | INV-2608 | Alpine Peak | $18,450.00 | **Denied** | DUP-01 (duplicate of INV-2604) | TC-57–60 |
| 9 | INV-2609 | Mountain Trail | $8,250.00 | **Manual Review** | freight 15% over contract | TC-73 |
| 10 | INV-2610 | Nordic Ski | CA$5,900 | **Manual Review** | VAL-04 (non-USD currency) | TC-07 |
| 11 | INV-2611 | Glacier Gear | $4,536.00 | **Denied** | VAR-01 (unit price 8% over contract) | TC-20 |
| 12 | INV-2612 | Basecamp Textiles | $6,400.00 | **Escalated** | FRD-01 (banking change < 30 days) | TC-61–64 |
| 13 | INV-2613 | Redrock Fixtures | $9,400.00 | **Escalated** | FRD-03 (structuring pattern, see below) | TC-65–68 |
| 14 | INV-2614 | Timberline Packs | $2,100.00 | **Needs Review** | one field below 0.90 (scanned PDF) | TC-09–14 |
| 15 | INV-2615 | Cascade Rope | $3,300.00 | **Returned to Vendor** | MAT-01 (no PO; vendor under contract, returned for the PO reference) | TC-29–32 |
| 16 | INV-2616 | Wasatch Freight | $9,500.00 | **Pending Budget Approval** | BUD-01 (Operations budget exhausted) | TC-37–40 |

Every scenario's designed outcome in the table above has been verified against the engine's actual output by the automated suite (`tests/`); the two agree.

### Rules that cannot fire on stored data (by design)

Three rules are intentional no-ops given the current schema. They are verified as such rather than left as apparent gaps:

| Rule | Why it cannot fire |
|---|---|
| DUP-01 (exact duplicate) | The unique constraint on vendor plus invoice number prevents a second matching row, and intake rejects a resubmission before it becomes a record. The constraint and intake are the real enforcement; the rule remains as defence-in-depth. |
| FRD-02 (address mismatch) | The remit-to address is not captured during extraction, so there is nothing to compare. |
| MAT-06 (multiple purchase orders) | The data model links one purchase order per invoice (D-16), so the condition cannot arise. |

### Notes on the engineered scenarios

**INV-2601 — Auto-Approve.** Total under $1,000, approved vendor, three-way match clean, variance under 2%, budget available, no duplicate, no fraud flag. The only invoice meeting every AUTO-01 condition; changing any one value should push it to a human.

**INV-2603 — the discount case.** Mountain Trail's 2/10 Net 30 terms mean PAY-03 reads the discount from the invoice notes and surfaces a deadline to the Band 2 approver. This is where the 20%-missed-discount goal is met.

**INV-2608 — duplicate.** Carries the same vendor and invoice number as INV-2604. DUP-01 denies it at stage 2, before it ever reaches routing.

**INV-2612 and the structuring set.** Basecamp's banking change within 30 days arms FRD-01 on INV-2612. Separately, INV-2613 is the third Redrock invoice inside 30 days (with two priors, RF-9010 at $9,600 and RF-9021 at $9,800, seeded as already-approved invoices dated within the prior month), each between 90% and 100% of the $10,000 Band 2 ceiling — the pattern FRD-03 is defined to catch (D-05). The two are kept on different vendors so each fraud rule can be tested in isolation.

**INV-2610 — currency.** Priced in Canadian dollars. VAL-04 routes it to manual review rather than attempting conversion, which is out of scope.

**INV-2614 — low confidence.** Supplied as a scanned image so OCR drives extraction and at least one field scores below 0.90. Ends in Needs Review — a human-review path, not a terminal decision — so it also exercises UC-04.

### Intake-level cases

Two cases never become invoice records; they test the intake gate itself.

| Case | Input | Expected | Tests |
|---|---|---|---|
| Unsupported file | A `.txt` file dropped in the watched folder | Moved to the rejected folder and logged; no invoice created | TC-79 |
| Re-ingestion | An already-archived file re-scanned | No second record created | TC-80 |

---

## Coverage

Every terminal outcome the system can reach is represented: Auto-Approve, Approved (all five bands), Denied (no PO, duplicate, price variance), Manual Review (freight, currency), Escalated (banking, structuring), Needs Review, Returned to Vendor, and Pending Budget Approval. Every rule family — VAL, DUP, FRD, VEN, MAT, VAR, BUD, AUTO, APR, PAY — fires in at least one scenario. The invoice PDFs are generated from this table so that each one reconciles against its PO and receiving report exactly as the outcome requires.
