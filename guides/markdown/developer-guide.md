# Developer Guide

*Wasatch Outdoor Supply Co. — invoice processing workflow*

A tour of the codebase for anyone extending or maintaining it: how the pieces fit, the conventions they share, and where to add a new extraction provider or business rule. It assumes the system is already installed (see the Installation Guide).

## Architecture at a glance

The system is a pipeline of independent layers, each with one job, that hand an invoice along. Data flows in one direction:

**PDF → extraction → rule engine → a decision → the web interface**

- **Extraction** turns a PDF into structured fields, each with a confidence score. It is provider-neutral: a stub, OpenAI, or Gemini, chosen by a setting.
- **The rule engine** takes an extracted invoice and decides its fate — approve, deny, escalate, review — by running it through fifty rules in nine ordered stages.
- **The action service** is how a person acts on that decision: approve, reject, return, void, or override, each guarded and audited.
- **The web application** is the interface over all of it. It never changes an invoice directly; every change goes through the rule engine or the action service.

Each layer depends only on the ones beneath it, so any one can be understood, tested, or replaced on its own. That separation is why adding live AI extraction was a three-file change, and why the whole suite runs offline on a stub.

## Project structure

```
app/
  config.py              Settings, read from .env
  database.py            Engine, session factory, declarative Base
  db/triggers.py         Append-only guards for the audit tables
  models/                SQLAlchemy models (reference, operational)
  extraction/
    base.py              Extractor interface + ExtractedFieldResult
    prompt.py            The shared extraction prompt
    pipeline.py          PDF -> text -> fields -> invoice record
    factory.py           Provider registry, keyed by LLM_PROVIDER
    providers/           stub, openai, gemini
  rules/
    engine.py            evaluate_invoice / evaluate_all
    context.py           RuleContext — loads all a rule needs
    outcome.py           RuleResult and the outcome vocabulary
    stage1_...stage9_... The nine rule stages
  services/actions.py    Human actions on an invoice
  web/
    main.py              FastAPI app and routes
    deps.py              Request DB session and the auth gate
    templates/           Jinja2 templates
scripts/                 init_db, seed, process_inbox, evaluate
tests/                   The pytest suite
docs/                    This documentation set
```

## The data layer

Models live in `app/models`, split into `reference` (data that arrives from the ERP and is read but not written — vendors, purchase orders, budgets, users, the rule catalogue) and `operational` (data the system creates — invoices, their lines, extracted fields, status history, rule evaluations).

Two design points run through every table. **Money is stored as integer cents**, never a floating-point dollar amount, so arithmetic is exact. **The audit tables are append-only** — the status history and the rule-evaluation log are protected by database triggers (installed by `db/triggers.py`) that reject any update or delete. A record of what happened can be added to, but never rewritten. The schema uses singular, lower_snake_case table names throughout.

## The extraction layer

Everything in `app/extraction` serves one interface, in `base.py`:

```python
class Extractor:
    def extract(self, invoice_text: str) -> list[ExtractedFieldResult]:
        ...
```

Each `ExtractedFieldResult` carries a field name, a value, a confidence score, and the source text it came from. `pipeline.py` orchestrates the flow: it reads a PDF to text (pdfplumber, with a Tesseract OCR fallback for scans), calls the configured extractor, resolves the vendor and purchase order against reference data, checks for duplicates, and persists the invoice. The **confidence gate** decides the result: a field read cleanly is trusted; a required field the model was unsure of routes the invoice to Needs Review for a human. The accept threshold is 0.90.

`factory.py` is the one place that maps a provider name to an implementation. It reads `LLM_PROVIDER` and returns the right extractor; an unknown or empty value falls back to the stub, so the system always runs. The stub is fully offline and deterministic — it is both the default for running without a key and the fixed target the real providers must reproduce, which is what lets the tests run for free.

## The rule engine

`app/rules` is where an extracted invoice becomes a decision. `engine.py` exposes `evaluate_invoice(session, invoice)`. It builds a `RuleContext` (`context.py`) — a single object that loads everything any rule might need: the purchase order, receiving reports, the contract and its prices, the department budget, the vendor's history and any banking change. Rules never query the database themselves; they read the context.

Rules are grouped into nine ordered stages — completeness, duplicates, fraud, vendor, three-way match, variance, budget, auto-approval, and routing. Each rule is a small function returning a `RuleResult` (`outcome.py`): pass, fail, or not-applicable. The engine runs them in order and stops at the **first blocking failure** — that rule's outcome (denied, escalated, manual review, and so on) becomes the invoice's fate, and the rule that decided it is recorded. An invoice that passes every stage is auto-approved or routed to an approver by dollar band.

## The action service

`app/services/actions.py` is the layer between people and the engine. It offers `approve`, `reject`, `return_to_vendor`, `send_for_reevaluation`, `void`, and `override`. Every one is guarded three ways — the invoice must be in a state that allows the action, the user must have the authority, and a reason must be present where one is required — and every one writes a single append-only history row naming the actor. Because all state changes funnel through one `_transition` helper, there is no path that changes an invoice without leaving an audit record. The committed budget is adjusted here too: added on approval, released if an approval is later reversed.

## The web application

`app/web` is a server-rendered FastAPI application with Jinja2 templates. `main.py` holds the routes; `deps.py` provides a request-scoped database session and the authentication gate that protects every page. Sessions are signed cookies. The web layer's rule is strict: it reads data freely, but to *change* an invoice it calls the action service or the rule engine — it never writes a status itself. That is what keeps the authority checks and the audit trail impossible to bypass from the interface.

The application also includes a small user-administration section under `/admin`, restricted to the CFO by a role gate. It can add users (writing a bcrypt-hashed password exactly as the seed does) and activate or deactivate them. Users are never hard-deleted — deactivation sets `is_active = 0`, so a person who has acted on invoices keeps their name in the audit trail while losing the ability to sign in. This mirrors the void-not-delete rule for invoices: access can be revoked, but the record is never destroyed.

## Conventions

| Convention | Rule |
|---|---|
| Money | Integer cents everywhere; never floats. |
| Dates | ISO 8601, UTC. |
| Table names | Singular, lower_snake_case. |
| Confidence | 0.90 accept threshold for extracted fields. |
| Audit tables | Append-only, enforced by database triggers. |
| Extraction | One `Extractor` interface; providers are interchangeable. |

## Extending the system

**Adding an extraction provider.** Copy an existing provider in `app/extraction/providers`, implement `extract` to return `ExtractedFieldResult` objects, and add one line to the registry in `factory.py`:

```python
_REGISTRY = {"stub": StubExtractor, "openai": _make_openai,
             "gemini": _make_gemini, "myprovider": _make_myprovider}
```

Nothing downstream changes — the pipeline, the confidence gate, and every test see the same shape regardless of which provider ran.

**Adding a business rule.** Write a function in the appropriate stage module that reads the `RuleContext` and returns a `RuleResult`, then add it to that stage's rule list. The engine picks it up in order; if it can block, it participates in the first-blocking-wins decision. Give it a code (following the existing `VAL`, `MAT`, `FRD` naming) so its result appears in the audit trail.

## Testing

The suite in `tests/` runs entirely offline and deterministically — it forces the stub provider and a throwaway database, so it never calls a real model or the network. It covers every rule stage, the action service, and the web routes, including a cross-cutting guard that no problem invoice can ever reach an approval state. Run it from the repository root:

```
pytest -q
```

A green result is the contract: the backend is proven, not merely asserted. The shared fixtures live in `tests/conftest.py`, and `tests/factories.py` builds invoices in any state for a test to act on.
