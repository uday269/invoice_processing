# Activity and Sequence Diagrams

*Wasatch Outdoor Supply Co. — invoice processing workflow*

Two views of behaviour. Activity diagrams show what happens and who does it; sequence diagrams show which components talk to each other, in what order.

## Activity — invoice lifecycle

![](../diagrams/activity-lifecycle.png)

Three swimlanes: the AP Specialist, the system, and the approver. Reading across the lanes shows how little of the work stays with a person.

| Step | Lane | Notes |
|---|---|---|
| Upload invoice | AP Specialist | Or the folder watcher, which enters at the same point |
| Create record, read document, extract, score | System | No human involvement |
| All fields confident? | System | The gate at 0.90 |
| Correct fields | AP Specialist | Only when the gate fails; corrected invoices go straight to rule evaluation, not back through extraction |
| Evaluate rules | System | The nine stages |
| Auto-approve rules met? | System | Yes ends the process without an approver |
| Approve or reject | Approver | The only decision a person makes |

Two things the diagram makes visible.

**The AP Specialist lane is nearly empty.** They upload and, sometimes, correct. Everything else happens without them — which is the entire point of the project, since today that lane holds every step.

**There are two end points.** An auto-approved invoice terminates in the system lane and never reaches an approver. That is the path that has to be safe on its own, because nobody looks at it.

## Activity — approval and escalation

![](../diagrams/activity-approval.png)

What happens between an invoice being routed and a decision being recorded.

| Decision | Outcome |
|---|---|
| Delegation active? | The delegate acts under the **delegator's** limit, not their own |
| Approver also entered it? | Reassigned to the next authority band |
| Approver responded? | Reminder at 3 days, escalation to the next band at 5 |
| Approve or reject? | Rejection requires a reason |

The two guard checks run before the approver sees anything. Separation of duties and the authority limit are not warnings shown after the fact — they change who the invoice goes to.

The escalation loop returns to the same decision point. An escalated invoice is still an invoice awaiting a response; it has simply moved up a band, and the original approver's inaction is recorded.

## Sequence — extraction

![](../diagrams/sequence-extraction.png)

Six participants, one pass.

| # | Interaction |
|---|---|
| 1–3 | Upload creates the record and stores the file |
| 4 | Extraction is queued rather than run inline, so a slow document never blocks the upload |
| 5 | The document is read — embedded text, or OCR for a scan |
| 6–7 | One call to the LLM, returning fields **and the source text each came from** |
| 8–9 | Arithmetic validation and confidence scoring, both in our code |
| 10–11 | Fields and status are saved |

The shape of this diagram is the architecture's central claim: **the LLM appears once, in the middle, and never at the end.** It receives text and returns structured fields. Every judgement after that — does the arithmetic reconcile, is this confident enough, what happens next — is made by deterministic code that can be tested and re-run with identical results.

## Sequence — approval

![](../diagrams/sequence-approval.png)

| # | Interaction |
|---|---|
| 1–4 | The approver's queue is fetched, filtered by assignee |
| 5–6 | Approve is submitted with a reason |
| 7–8 | The store is asked who created the invoice; separation of duties is checked |
| 9 | The authority limit is checked against the invoice total |
| 10 | The rule engine confirms no blocking rule is still active |
| 11–13 | Status is set and the audit service appends the history row |
| 14 | Confirmation returns to the approver |

Every check sits between the request and the status change. A failed check refuses the request and writes nothing — there is no window in which an invoice is approved and then un-approved.

Note that the audit row is written by the audit service, not by the routing service. Only one component may append history, which is what makes "every decision is recorded" a guarantee rather than a habit.

## Where these fit

| Diagram | Answers |
|---|---|
| Context diagram | What is inside the system and what is outside |
| Data flow diagram | What data moves between processes and stores |
| Activity diagrams | What happens, in what order, and who does it |
| Sequence diagrams | Which components exchange which messages |
| State diagram | What states an invoice can be in and how it moves |

Five notations describing the same system from five angles. Each answers a question the others cannot.
