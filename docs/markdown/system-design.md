# System Design

*Wasatch Outdoor Supply Co. — invoice processing workflow*

How the software is put together: layers, components, the API, error handling, and who is allowed to do what.

## Architecture

![](../diagrams/architecture.png)

A layered monolith. One application, four layers, each depending only on the layer beneath it. The interface layer never touches the database; the domain layer never knows an HTTP request exists.

Why a monolith rather than services: at 400 invoices a month there is nothing to scale independently, and splitting the pipeline across services would add network calls, deployment complexity, and failure modes without buying anything. The layer boundaries give the separation that matters; process boundaries would only add cost.

| Layer | Contains | Rule |
|---|---|---|
| Interface | Jinja2 templates, FastAPI routes | Translates HTTP to service calls. No business logic. |
| Application | Intake, extraction, routing, rule engine, audit | All business logic. Knows nothing about HTTP or SQL. |
| Domain | Entities, validation, rule definitions | Pure data and rules. No dependencies on anything above. |
| Data access | SQLAlchemy repositories, file store | All persistence. The only layer that writes SQL. |

### Components

| Component | Responsibility |
|---|---|
| Intake service | Accepts uploads, scans the watched folder, creates invoice records, archives source files |
| Extraction service | Classifies the document, reads text or runs OCR, calls the LLM, validates arithmetic, scores confidence |
| Rule engine | Loads active rules, evaluates the nine stages in order, records every result |
| Routing service | Resolves the approver from amount and department, handles reminders, escalation, and delegation |
| Audit service | Writes append-only history rows. The only component permitted to write to the history table. |
| Repositories | One per aggregate: invoices, vendors, purchase orders, rules, history |

Audit writes go through one component on purpose. If any service could append history directly, "every decision is recorded" becomes a convention rather than a guarantee.

### Source organisation

| Location | Contents |
|---|---|
| Application entry point | FastAPI application and startup |
| Configuration | Settings read from the environment |
| API module | Route handlers, one per resource group |
| Services module | Intake, extraction, rules, routing, audit |
| Domain module | Entities, validation schemas, rule definitions |
| Data module | Repositories, database session, migrations |
| Templates | Jinja2 page templates |
| Static | Stylesheets |

Each module maps to exactly one architectural layer, so a file's location tells you what it is allowed to depend on.

## API

REST over JSON. FastAPI generates the OpenAPI document, so `/docs` is always current.

### Invoices

| Method | Path | Purpose | Roles |
|---|---|---|---|
| POST | `/invoices` | Upload an invoice file | AP Specialist, AP Manager |
| GET | `/invoices` | List with filters: status, vendor, date range | All authenticated |
| GET | `/invoices/{id}` | Full detail — fields, rule results, history | All authenticated |
| GET | `/invoices/{id}/document` | The original file | All authenticated |
| POST | `/invoices/{id}/void` | Void with a reason | AP Manager |

### Review

| Method | Path | Purpose | Roles |
|---|---|---|---|
| GET | `/review/queue` | Invoices in Needs Review | AP Specialist, AP Manager |
| GET | `/invoices/{id}/fields` | Extracted fields with confidence and source text | AP Specialist, AP Manager |
| PATCH | `/invoices/{id}/fields` | Submit corrections | AP Specialist, AP Manager |

### Approval

| Method | Path | Purpose | Roles |
|---|---|---|---|
| GET | `/approvals/queue` | Invoices awaiting this user | Any approver |
| POST | `/invoices/{id}/approve` | Approve | Approver at or above the band |
| POST | `/invoices/{id}/reject` | Reject with a reason | Approver at or above the band |
| POST | `/invoices/{id}/override` | Override a denial with justification | CFO only |
| POST | `/delegations` | Create a dated delegation | Any approver |

### Exceptions and reporting

| Method | Path | Purpose | Roles |
|---|---|---|---|
| GET | `/exceptions/manual-review` | Manual review queue | Finance Specialist |
| GET | `/exceptions/warehouse` | Quantity discrepancies | Receiving Clerk |
| GET | `/exceptions/escalated` | Fraud escalations | Finance Director, Controller, CFO |
| POST | `/invoices/{id}/resolve` | Record an exception resolution | Role matching the queue |
| GET | `/reports/aging` | Invoices past their processing target | AP Manager, Controller |

### Conventions

- `POST` returns `201` with the created resource; `PATCH` returns `200` with the updated one
- Errors return a problem object: `{"error": "code", "message": "...", "field": "..."}` — never a bare status code
- Every state-changing call requires a reason where the rules require one; a missing reason is `422`, not a silent default
- No endpoint deletes anything

## Error handling

Failures are classified, and each class has a defined response. Nothing crashes the pipeline.

| Class | Example | Response | Invoice ends up |
|---|---|---|---|
| Input | Unsupported file type | `400` with the reason | Not created; file moved to rejected |
| Validation | Corrections that still don't reconcile | `422` naming the failing check | Stays in Needs Review |
| Authorisation | AP Specialist attempts an override | `403` | Unchanged |
| Not found | Unknown invoice id | `404` | — |
| Extraction | OCR returns nothing | Logged, no HTTP error | Extraction Failed |
| Partial extraction | Some fields unreadable | Logged | Needs Review |
| External | LLM unavailable | Retried three times with backoff | Stays queued, then Needs Review |
| Internal | Unhandled exception | `500`, full trace to logs, generic message to the user | Unchanged; transaction rolled back |

Two rules run through all of it. **State changes are transactional** — an invoice never lands in a state without its history row, because both are written in one transaction. And **user-facing messages never leak internals**: the user sees what went wrong and what to do, the log gets the stack trace.

## Security

| Concern | Approach |
|---|---|
| Authentication | Session-based login, named accounts, no shared logins |
| Password storage | Hashed with bcrypt, never stored or logged in plain text |
| Authorisation | Checked in the service layer, not the template — hiding a button is not access control |
| Secrets | Environment variables via `.env`, which is gitignored; `.env.example` documents the keys |
| SQL injection | Parameterised queries through SQLAlchemy; no string-built SQL |
| File uploads | Type and size validated, stored outside the web root, renamed on save |
| Sensitive data to the LLM | Invoice text only; no credentials, no banking details from the vendor master |
| Audit | Every state change attributable to a named user; history append-only |

The authorisation point matters. Every restricted endpoint checks the caller's role in the service layer, so a direct API call from outside the UI is refused the same way a hidden button would be.

## Roles and permissions

| Capability | AP Specialist | AP Manager | Approver | Finance Specialist | Receiving | Finance Director | Controller | CFO |
|---|---|---|---|---|---|---|---|---|
| Upload invoice | ✅ | ✅ | | | | | | |
| View any invoice | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Correct extracted fields | ✅ | ✅ | | ✅ | | | | |
| Approve or reject | | | ✅ | | | ✅ | | ✅ |
| Resolve manual review | | | | ✅ | | | | |
| Resolve quantity discrepancy | | | | | ✅ | | | |
| View fraud detail | | ✅ | | | | ✅ | ✅ | ✅ |
| Override a denial | | | | | | | | ✅ |
| Void an invoice | | ✅ | | | | | | |
| Aging report | | ✅ | | | | | ✅ | |
| Manage delegations | | ✅ | ✅ | | | ✅ | ✅ | ✅ |

Approvers hold an authority limit as well as a role. Holding the Approver role permits approval; the limit decides which invoices. An Operations Director cannot approve $60,000 regardless of role.

**Separation of duties is enforced independently of all of this.** Whoever entered an invoice cannot approve it, even if their role and limit allow it. The check compares the approver to the user on the invoice's creation history row.

## Deployment

Single machine, two processes: the web application and a background worker that watches the intake folder and retries failed extractions.

SQLite lives in one file next to the application. Backup is a file copy. The scheduler is a separate process so a stuck extraction can't block the web interface.

For production the same code runs behind a reverse proxy with TLS terminated there, and the database moves to PostgreSQL by changing one connection string — SQLAlchemy makes that a configuration change, not a rewrite.
