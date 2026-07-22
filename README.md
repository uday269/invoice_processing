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

**Analysis**

- [Project Overview](docs/markdown/project-overview.md) — the problem, goals, scope, risks, and stakeholders
- [Requirements](docs/markdown/requirements.md) — business, functional, and non-functional requirements with acceptance criteria
- [Business Rules](docs/markdown/business-rules.md) — the approval policy translated into testable rules
- [Use Cases](docs/markdown/use-cases.md) — actors, use cases, and the traceability matrix
- [Context and Data Flow](docs/markdown/data-flow.md) — system boundary, processes, and data stores
- [Activity and Sequence Diagrams](docs/markdown/process-diagrams.md) — behaviour by swimlane and by component

**Design**

- [Data Model](docs/markdown/data-model.md) — entities, relationships, and key tables
- [Database Schema](docs/markdown/database-schema.md) — tables, columns, constraints, and indexes
- [System Design](docs/markdown/system-design.md) — architecture, API, error handling, security, and roles
- [User Interface Design](docs/markdown/ui-design.md) — thirteen wireframes and navigation
- [Workflow Design](docs/markdown/workflow-design.md) — the processing pipeline, extraction, confidence, and states

**Reference**

- [Design Decisions](docs/markdown/design-decisions.md) — where the policy was silent or ambiguous, and what we chose

Each document is also available as a Word file in [docs/word-files](docs/word-files).

## Structure

```
docs/markdown/      Documentation source (renders on GitHub)
docs/word-files/    Word version of each document
docs/diagrams/      Diagram images
src/                Application code
tests/              Tests
data/               Sample invoices
reports/            Progress reports
```

## Stack

Python 3.11 · FastAPI · SQLite · SQLAlchemy · Pydantic · pdfplumber and Tesseract for reading PDFs · Jinja2 for the review interface · Mermaid for diagrams.

All open source, no licensing cost, runs on any OS. No orchestration frameworks — the data flow stays readable in the source.

## Status

Analysis and design are complete. Implementation has not started, so `src/` and `tests/` are empty.

| Stage | State |
|---|---|
| Business understanding | Complete |
| Requirements and business rules | Complete |
| Systems analysis | Use cases, data flow, and data model complete |
| System design | Architecture, schema, API, and interface complete |
| Implementation | Not started |
| Testing | Not started |
| Guides | Not started |

## Setup

Instructions arrive with the first working code. This repository is documentation only for now.

## Data

All company, vendor, and invoice data here is made up. Nothing real.

## License

MIT
