# Installation Guide

*Wasatch Outdoor Supply Co. — invoice processing workflow*

How to get the system running on a fresh machine, from cloning the repository to signing in to the web application. Every step is a single command; the whole setup takes a few minutes and needs no database server and no paid service.

## What you will end up with

A running invoice processing application: a web interface for uploading and working invoices, a rule engine that decides each invoice's fate, and a seeded set of realistic sample data to explore. Extraction runs offline on a built-in stub by default, so the system works with nothing configured; adding a free Google Gemini key switches it to live AI reading.

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.11 or newer | Developed and tested on 3.13. |
| Git | To clone the repository. |
| Tesseract and Poppler | Optional. Needed only to read scanned (image) PDFs; digital PDFs need neither. On macOS: `brew install tesseract poppler`. |
| Google Gemini API key | Optional. Enables live AI extraction. The free tier is sufficient. Without it, the system uses the offline stub. |

## 1. Get the code

```
git clone <repository-url>
cd invoice_processing
```

## 2. Create and activate a virtual environment

```
python -m venv .venv
source .venv/bin/activate
```

On Windows, activate with `.venv\Scripts\activate` instead. Every later command assumes the environment is active — the prompt shows `(.venv)` when it is.

## 3. Install the dependencies

```
pip install -r requirements.txt
```

## 4. Configure the environment

Copy the template to a real environment file:

```
cp .env.example .env
```

The defaults run the system offline with no key. To enable live AI extraction, edit `.env` and set the values below.

| Variable | Default | Purpose |
|---|---|---|
| `LLM_PROVIDER` | `stub` | Extraction provider. `stub` reads invoices offline with no key; `gemini` uses live AI. |
| `GEMINI_API_KEY` | — | Your Google AI Studio key. Required only when `LLM_PROVIDER` is `gemini`. |
| `LLM_MODEL` | provider default | Optional. For example `gemini-flash-lite-latest`. |
| `DATABASE_URL` | `sqlite:///invoices.db` | The database. SQLite by default — a single file, no server. |
| `SESSION_SECRET` | `dev-secret-change-me` | Signs the web session cookie. Change this for any real deployment. |

The `.env` file holds secrets and is never committed; only `.env.example` (with empty values) is in the repository.

## 5. Initialise the database

```
python -m scripts.init_db
```

This creates the schema and installs the append-only guards that protect the audit tables. It is safe to run again — existing tables are left in place.

## 6. Seed the sample data

```
python -m scripts.seed
```

This loads the fictional dataset: departments and budgets, users, vendors, purchase orders with receiving reports, the rule catalogue, and two historical invoices. It refuses to run twice; to rebuild from scratch, run `python -m scripts.seed --reset`.

## 7. Load the sample invoices (optional)

The seed gives you reference data and enough to sign in. To populate the system with the full set of demonstration invoices, place the sample invoice PDFs in `data/inbox/` and run:

```
python -m scripts.process_inbox
python -m scripts.evaluate
```

The first command reads each PDF and creates an invoice; the second runs the rule engine over them. Each invoice lands in its outcome state — approved, denied, escalated, needs review, and so on.

## 8. Run the application

```
uvicorn app.web.main:app --reload
```

Open **http://127.0.0.1:8000** in a browser. You will be sent to the sign-in page.

## 9. Sign in

Every seeded account uses the shared development password `wasatch-dev`, documented in `.env.example` — never a real credential. A few accounts to start with:

| Username | Role | Notes |
|---|---|---|
| `glindberg` | CFO | Override authority; can approve any amount. |
| `mellison` | AP Manager | Can void invoices. |
| `lortiz` | Department Manager | Approves up to $10,000. |
| `nfoss` | Purchasing Supervisor | Approves up to $2,499.99. |

Signed in, you land on the dashboard — the money awaiting a decision, counts by status, and recent activity.

## 10. Run the tests

```
pytest -q
```

The full suite runs offline and deterministically, with no key and no network, and should report all tests passing. A green result confirms the installation is sound.

## Where to go next

The **User Guide** explains how to work invoices in the interface. The **Developer Guide** explains the codebase and how to extend it. The **Troubleshooting Guide** covers the common setup problems and their fixes.
