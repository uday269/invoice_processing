# Invoice Processing Workflow

An AI-assisted invoice processing workflow for Wasatch Outdoor Supply Co., a wholesale outdoor gear distributor.

Their Accounts Payable team handles about 400 vendor invoices a month, all by hand — reading each one, typing the data in, checking it against payment policy from memory, and emailing a manager for approval. This project reads invoices automatically, applies payment policy as explicit rules, and routes each invoice to the right approver. A person still approves every payment.

```mermaid
flowchart LR
    A[Intake<br/>email or upload] --> B[Extract<br/>read the invoice]
    B --> C[Evaluate<br/>apply the rules]
    C --> D[Route<br/>to the right approver]
    D --> E[Decide<br/>human approves]
```

## Documentation

- [Project Overview](docs/markdown/project-overview.md) — the problem, goals, scope, and stakeholders
- [Requirements](docs/markdown/requirements.md) — business, functional, and non-functional requirements with acceptance criteria
- [Business Rules](docs/markdown/business-rules.md) — the approval policy translated into testable rules
- [Context and Data Flow](docs/markdown/data-flow.md) — system boundary, processes, and data stores
- [Data Model](docs/markdown/data-model.md) — entities, relationships, and key tables
- [System Design](docs/markdown/system-design.md) — architecture, API, error handling, security, and roles
- [Workflow Design](docs/markdown/workflow-design.md) — the processing pipeline, extraction, confidence, and states
- [Use Cases](docs/markdown/use-cases.md) — actors, use cases, and the traceability matrix
- [Design Decisions](docs/markdown/design-decisions.md) — where the policy was silent or ambiguous, and what we chose
- [System Design](docs/markdown/system-design.md) — architecture, API, error handling, security, and roles
- [Workflow Design](docs/markdown/workflow-design.md) — how an invoice is processed, and where AI is used

## Structure

```
docs/markdown/    Documentation source (renders on GitHub)
docs/word-files/   Word versions of each document
docs/diagrams/    Diagram images
src/              Application code
tests/            Tests
data/             Sample invoices
reports/          Progress reports
```

## Stack

Python 3.11 · FastAPI · SQLite · SQLAlchemy · Pydantic · pdfplumber and Tesseract for reading PDFs · Jinja2 for the review interface · Mermaid for diagrams.

All open source, no licensing cost, runs on any OS. No orchestration frameworks — the data flow stays readable in the source.

## Setup

Coming with the first working code. Documentation only for now.

## Data

All company, vendor, and invoice data here is made up. Nothing real.

## License

MIT
