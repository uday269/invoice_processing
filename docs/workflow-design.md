# Workflow Design

How an invoice actually moves through the system, and where the AI sits.

## The core rule

**The AI reads. It never decides.**

The language model turns a messy document into structured fields. Every decision after that — approve, deny, route, flag — is made by deterministic code walking the rules catalog. Ask the model "should we pay this invoice?" and you get a confident, unverifiable answer. Ask it "what is the invoice total?" and you get something you can check against arithmetic.

This is why the same invoice always produces the same decision, and why the system can name the rule that produced it.

## Processing pipeline

![](diagrams/processing-pipeline.png)

| Stage | What happens | Who does it |
|---|---|---|
| Intake | File arrives by upload or from the watched folder; stored and recorded | Code |
| Classify | Does the PDF contain a text layer, or is it a scan? | Code |
| Read | Embedded text via pdfplumber, or Tesseract OCR for scans | Code |
| Structure | Raw text becomes typed fields; free-text notes are parsed for payment terms | LLM |
| Validate | Arithmetic, lookups, date sanity | Code |
| Score | Confidence assigned per field | Code |
| Gate | Confident fields proceed; anything doubtful goes to a person | Code |
| Evaluate | Nine rule stages, in order | Code |
| Record | Outcome plus the full evaluation trail | Code |

One LLM call per invoice. Everything else is ordinary Python.

## Extraction

Two paths in, one path out.

**Digital PDFs** (~80% expected) go through pdfplumber. The text is already in the file, so this is fast, free, and lossless.

**Scans** go through Tesseract. Slower and noisier, which is why OCR-sourced fields start with lower confidence.

Either way the raw text goes to the model with a strict output schema. The model's job is to identify which number is the total and which is the tax — not to compute anything.

### What the model is asked for

| Group | Fields |
|---|---|
| Header | vendor name, vendor ID, invoice number, invoice date, shipment date, PO number, currency |
| Money | subtotal, freight, tax, total |
| Lines | description, SKU, quantity, unit price, line total, line tax |
| Notes | payment terms, discount offer and deadline, delivery conditions, anything unusual |

The notes field is where this earns its keep. "2% discount if paid within 10 days" is a sentence, not a form field — regular expressions handle the common phrasings and fall over on the rest. That's genuinely a language problem.

### Rules for the prompt

- Return JSON matching the schema, nothing else
- Never infer a missing value — return null and let a rule handle it
- Never do arithmetic; report what's printed
- Quote the source text for every field so a reviewer can check it
- Temperature 0

Prompts are versioned in the repository. When a prompt changes, the extraction results change, and we need to know which version produced which output.

## Confidence

We do **not** ask the model how confident it is. Self-reported confidence from a language model is not calibrated — it will report 0.95 on a hallucinated vendor name. Confidence is computed from checks the code can perform.

| Signal | Weight |
|---|---|
| Source: embedded text vs OCR | OCR starts lower |
| Field matches its expected format (date parses, currency is well-formed) | High |
| Value found verbatim in the source text | High |
| Vendor ID resolves to the approved vendor list | High |
| PO number resolves to a real PO | High |
| Line totals sum to subtotal; subtotal + freight + tax = total | Strong signal across all money fields |

The arithmetic check is the most valuable one. If the numbers don't reconcile, at least one is wrong, and none of them are trusted.

### Thresholds

| Score | Handling |
|---|---|
| 0.90 and above | Accepted automatically |
| 0.70 – 0.89 | Invoice goes to review, field highlighted |
| Below 0.70 | Invoice goes to review, field blank and required |

Any single field below 0.90 sends the whole invoice to review. This is deliberately cautious — a wrongly approved invoice costs far more than a minute of a clerk's attention, which is the same asymmetry behind the zero-false-approval guardrail.

## Human review

The reviewer sees the invoice image on one side and the extracted fields on the other, with low-confidence fields highlighted and the model's quoted source text next to each one.

They correct what's wrong and submit. The corrections are stored alongside the original values — that record is the accuracy measurement, and it's the raw material if extraction is ever improved.

Review is about **data**, not decisions. A reviewer fixes a misread total; they do not approve the invoice. Approval happens later, by the person the routing rules name.

## Invoice states

![](diagrams/invoice-states.png)

| State | Meaning | Exit |
|---|---|---|
| Received | Stored, not yet read | Automatic |
| Extracting | Being read | Automatic |
| Needs Review | Low confidence somewhere | Human corrects |
| Extraction Failed | Unreadable file | Human handles manually |
| Evaluating | Rules running | Automatic |
| Auto-Approved | Cleared under AUTO-01 | Terminal |
| Pending Approval | Waiting on the named approver | Approver acts |
| Pending Budget | Budget unavailable | Budget confirmed |
| Manual Review | Finance Specialist required | Specialist decides — approve, deny, or return |
| Warehouse Check | Quantity discrepancy | Receiving responds, returns to Evaluating |
| Escalated | Fraud indicator present | Finance Director decides — approve or deny |
| Approved / Denied / Returned to Vendor | Terminal | — |

Escalation and manual review are **two-way**. A fraud flag is a request for senior judgement, not a verdict — the indicators are deliberately over-sensitive (a weekend arrival trips FRD-07; a round total trips FRD-04), so most escalations should end in approval. That is the cost of a zero-false-approval guardrail: many false alarms to catch one real case.

Every transition writes a row to the history table with who, when, and which rule. Nothing changes state silently.

## When things break

The system never crashes on a bad invoice. Every failure has a destination.

| Failure | Response |
|---|---|
| File isn't a readable PDF or image | Extraction Failed, with the reason |
| PDF has no text and OCR returns nothing | Extraction Failed |
| LLM returns malformed JSON | Retry once, then Needs Review with raw text attached |
| LLM API unavailable or rate-limited | Invoice stays queued, retried with backoff; nothing is lost |
| Arithmetic doesn't reconcile | Needs Review, money fields flagged |
| Vendor or PO doesn't resolve | Continue — the rules deny it properly, with a reason a person can read |

That last one matters. An unrecognised vendor is not a system error; it's exactly the case VEN-01 exists to catch. Failing loudly at extraction would lose the audit record of a denial that should be recorded.

## Open questions

| # | Issue |
|---|---|
| 1 | Confidence thresholds of 0.90 and 0.70 are starting values. They should be tuned against the labeled invoice set once it exists. |
| 2 | Should a reviewer be able to correct a field the system marked as confident? Argues for showing every field as editable, against making review slower. |
| 3 | How long do we retry a failed LLM call before parking the invoice for manual entry? |
| 4 | If OCR quality is poor across the board, is manual entry of scans an acceptable fallback for this release? |
