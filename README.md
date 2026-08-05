# Wasatch Invoice Processing

An AI-assisted accounts-payable system that reads incoming invoices, checks them against a bank of business rules, and routes each one to the right outcome — auto-approved, sent to an approver, flagged for review, or denied — with a complete, permanent audit trail behind every decision.

All company, vendor, employee, and invoice data in this repository is fictional.

---

## What it does

A user drops a PDF invoice into the application. From there the system:

1. **Reads it** with AI, extracting the vendor, purchase order, amounts, and line items — each with a confidence score.
2. **Checks it** against fifty business rules in nine ordered stages: completeness, duplicates, fraud signals, vendor standing, the three-way match, price variance, budget, and approval routing.
3. **Decides** its fate — cleared automatically if small and clean, routed to the right approver by dollar band, held for a human where a field was uncertain, or denied where a rule blocks it.
4. **Records** every step in an append-only history: who acted, when, why, and which rule fired.

A person confirms anything the AI was unsure of, approvers act within their authority, and no invoice can be paid without passing every check — or leaving a record.

## Architecture

The system is a pipeline of independent layers, each with one job:

```
PDF  →  extraction  →  rule engine  →  a decision  →  web interface
```

- **Extraction** turns a PDF into structured fields. It is provider-neutral — an offline stub, OpenAI, or Google Gemini, chosen by a setting.
- **The rule engine** takes an extracted invoice and decides its outcome, stopping at the first rule that blocks.
- **The action service** is how a person acts on that decision (approve, reject, return, void, override), each guarded and audited.
- **The web application** (FastAPI + Jinja2) is the interface over all of it. It never changes an invoice directly — every change goes through the rule engine or the action service, so the authority checks and the audit trail cannot be bypassed.

Each layer depends only on the ones beneath it, which is why adding live AI extraction was a three-file change and why the entire test suite runs offline.

## Technologies

| Area | Technology |
|---|---|
| Language | Python 3.11+ |
| Web | FastAPI, Jinja2, Uvicorn |
| Database | SQLite (via SQLAlchemy) |
| PDF reading | pdfplumber, with a Tesseract OCR fallback for scans |
| AI extraction | Google Gemini, behind a provider-neutral interface |
| Testing | pytest |

## Quick start

```
git clone <repository-url>
cd invoice_processing
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m scripts.init_db
python -m scripts.seed
uvicorn app.web.main:app --reload
```

Open **http://127.0.0.1:8000** and sign in as `glindberg` with the password `wasatch-dev`. The full walkthrough — including how to enable live AI extraction — is in the [Installation Guide](guides/markdown/installation-guide.md).

To run the tests:

```
pytest -q
```

The suite runs entirely offline, with no API key and no network, and covers every rule outcome, the action service, and the web routes.

## Documentation

**Guides** — how to run and use the system:

- [Installation Guide](guides/markdown/installation-guide.md) — set up and run it on a fresh machine.
- [User Guide](guides/markdown/user-guide.md) — work invoices in the interface.
- [Developer Guide](guides/markdown/developer-guide.md) — the codebase, conventions, and how to extend it.
- [FAQ](guides/markdown/faq.md) — common questions.
- [Troubleshooting Guide](guides/markdown/troubleshooting-guide.md) — common problems and fixes.

Each guide is also available as a Word document under `guides/word-files/`.

**Design documents** — the systems analysis and design artifacts (requirements, use cases, business rules, data model, wireframes, and more) are in the [`docs/`](docs/) folder, in both Markdown and Word.

## Project structure

```
app/            The application: config, models, extraction, rules, services, web
scripts/        Setup and batch commands: init_db, seed, process_inbox, evaluate
tests/          The pytest suite
guides/         Installation, user, developer, FAQ, and troubleshooting guides
docs/           Systems analysis and design documents
data/           Invoice intake, archive, and rejected folders
```

## Configuration and data

The system runs on SQLite (a single file, no server) and reads its settings from a `.env` file. Extraction defaults to an offline stub, so the application runs and its tests pass with no API key; setting a Google Gemini key enables live AI reading. All seeded data is fictional, and the shared development password is documented openly in `.env.example` — never a real credential.
