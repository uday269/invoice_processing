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

- [Project Overview](docs/project-overview.md) — the problem, goals, scope, and stakeholders
- [Business Rules](docs/business-rules.md) — the approval policy translated into testable rules

## Structure

```
docs/       Documentation
src/        Application code
tests/      Tests
data/       Sample invoices
reports/    Progress reports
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
