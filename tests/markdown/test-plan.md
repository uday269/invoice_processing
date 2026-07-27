# Test Plan

*Wasatch Outdoor Supply Co. — invoice processing workflow*

How the system is verified: what is tested, at which level, against what data, and the criteria for calling testing done.

## Approach

Testing is scenario-driven. The sample dataset defines sixteen invoices and two intake cases, each engineered to reach one outcome by tripping one rule. Every rule in the catalog fires in at least one scenario, so a passing suite is evidence that each rule works — not that the code merely runs.

Two properties make this tractable. The decision core is deterministic: the same invoice always produces the same outcome, because every decision after extraction is made by code walking the rules catalog, not by the model. And the model call is stubbed in tests with recorded outputs, so extraction tests are repeatable and cost nothing.

One target outranks all others. **No invoice is ever auto-approved in violation of policy.** A test that lets a policy-violating invoice through is a critical failure regardless of how many others pass. The suite is weighted toward the paths that could breach that guardrail — auto-approval, fraud, and the three-way match.

## Test levels

| Level | Verifies | Example |
|---|---|---|
| Unit | A single rule, validator, or the confidence scorer in isolation | VAR-01 denies at 8% over contract but not at 1% |
| Integration | Pipeline stages working together against a seeded database | Extraction → validation → rule evaluation produces one recorded outcome |
| System | A whole invoice from intake to terminal state, through the demo and the API | INV-2604 uploaded ends Approved and routed to the Operations Director |
| Acceptance | The scenarios a business reviewer signs off, run as written | Each of the sixteen invoices reaches its designed outcome |

## Environment

| Element | Choice |
|---|---|
| Runtime | Python, the same version the application targets |
| Database | A freshly seeded copy of the synthetic dataset per test run — never a shared or production store |
| Model | Stubbed with recorded responses; no live API call, no key, no cost, no variability |
| OCR | Real Tesseract on the supplied scanned samples, so the OCR path is genuinely exercised |
| Isolation | Each test starts from the seeded state and leaves no residue |

## Test data

All test data is the synthetic dataset in [Sample Data](sample-data.md): ten vendors, twelve purchase orders with matching receiving reports, three departments with budgets, thirteen users across the approval bands, one seeded banking change, and the eighteen invoice and intake scenarios. No real vendor, employee, or financial data appears anywhere.

## Entry criteria

| Before testing begins |
|---|
| The dataset is seeded and loads without error |
| The rules catalog is present and active |
| The component under test builds and starts |

## Exit criteria

| Before testing is called complete |
|---|
| Every test case TC-01 to TC-84 has been run and its result recorded |
| No critical or major defect is open |
| Every rule in the catalog is exercised by at least one passing case |
| The zero-false-approval guardrail holds across the full suite |

## Defect severity

| Severity | Definition | Example |
|---|---|---|
| Critical | A policy-violating decision, data loss, or a security bypass | An invoice with a fraud flag is auto-approved |
| Major | A rule produces the wrong outcome, or a required record is missing | A Band 3 invoice routes to a Band 2 approver |
| Minor | Correct outcome, flawed presentation or wording | A discount deadline shows but is off by a day |
| Cosmetic | No functional impact | A queue column is mislabelled |

## Not tested here

Payment execution, general-ledger posting, currency conversion, and the creation or management of purchase orders and receiving reports are out of scope for the system and therefore not tested. Load beyond the stated per-invoice and setup-time targets is not tested; at four hundred invoices a month there is no load case to answer.

## Traceability

Every test case traces upward to a rule and a requirement, and every requirement traces down to at least one test. The full grid is the [Requirements Traceability Matrix](traceability-matrix.md).
