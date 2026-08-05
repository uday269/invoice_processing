# User Guide

*Wasatch Outdoor Supply Co. — invoice processing workflow*

How to work invoices in the web interface: uploading them, reviewing what the system read, and approving, rejecting, or returning them. Everything here happens in the browser — no commands, no files to touch.

## Who uses the system

Accounts payable staff and approvers. What you can see is the same for everyone; what you can *do* depends on your role. Approvers can clear invoices up to their authority limit, the AP Manager can void records, and the CFO can override any decision and manage user accounts. You sign in as yourself, and every action you take is recorded against your name.

## Signing in

Open the application in a browser and enter your username and password. You land on the dashboard. To sign out, use the link by your name at the bottom of the sidebar.

## The dashboard

The dashboard answers one question: what needs attention right now. At the top are two figures — the total value of invoices awaiting a decision, and the number of invoices in the system. Below them, a card for each kind of work (needs review, pending approval, escalated, and so on) shows how many invoices are in that state; clicking a card takes you to that queue. A recent-activity list shows the latest invoices and their status. It is the natural place to start a shift.

## Uploading an invoice

Choose **Upload invoice** in the sidebar, select a PDF, and submit. The system reads the invoice with AI, checks it against the rules, and files it — all in one step. When it finishes, you are taken to the new invoice, where its status tells you what happened:

- If everything was clear and clean, it may be **auto-approved** or routed straight to an approver.
- If the AI could not read a field with confidence, it lands in **Needs Review** for you to check.
- If it repeats an invoice already in the system, it is caught as a duplicate and you are shown the original.

A digital PDF (one emailed from a vendor's system) reads best. A scanned image reads too, but is more likely to need review — which is the system deferring to a human when it is unsure, by design.

## Finding invoices

There are three ways to reach invoices, each suited to a different need:

- **Invoices** — the full list, every status. Search by invoice number and filter by status. Use this when you know what you are looking for.
- **Intake** — invoices still being read, before any decision. In practice this is mostly the Needs Review pile: invoices the AI flagged as uncertain, waiting for a human to confirm the fields.
- **Exceptions** — invoices that read cleanly but a rule has flagged for a person: pending approval, escalated, manual review, pending budget. This is the approver's work queue, grouped by what each invoice needs.

The flow reads left to right: an invoice arrives and is read (**Intake**), then either clears automatically or waits for a person (**Exceptions**), and is always findable in the full **Invoices** list.

## Reading an invoice

Opening an invoice shows everything about it on one page:

- **Summary** — dates, currency, the amounts, payment terms, and when it was received.
- **Line items** — each SKU, description, quantity, unit price, and line total.
- **Rule results** — every rule the engine evaluated, with a pass, fail, or not-applicable mark and a short reason. This is *why* the invoice is where it is.
- **History** — a timeline of every status change: when it happened, who or what caused it, and any reason given. This is the audit trail.

The **View invoice PDF** button opens the original document, so you can always check the extracted data against the source.

## Reviewing and correcting

When an invoice is in **Needs Review**, the AI read it but was not confident about one or more fields. Choose **Review & correct** to open a screen with the source PDF on one side and the extracted fields on the other. Fields the AI was unsure about are highlighted. Read the invoice, correct or fill in the flagged fields, and submit. The system records your corrections, then re-checks the invoice against the rules — so it moves on to its proper outcome. This is the human-in-the-loop step: the AI does the reading, and a person confirms anything it could not be sure of.

## Acting on an invoice

The actions available on an invoice depend on its state and your role. When an action applies, its button appears on the invoice page.

| Action | Who | When | Effect |
|---|---|---|---|
| Approve | An approver whose limit covers the amount, or the CFO | Awaiting a decision | The invoice is approved and its budget committed. |
| Reject | Same as approve | Awaiting a decision | The invoice is denied. A reason is required. |
| Return to vendor | Same as approve | Awaiting a decision | Sent back to the vendor. A reason is required. |
| Send for re-evaluation | Any signed-in user | Awaiting rework (needs review, warehouse check) | After the underlying data is corrected, the invoice is re-checked. |
| Void | AP Manager | Any state except an approved invoice | The record is cancelled but kept forever. A reason is required. |
| Override | CFO only | Any state except voided | Forces the invoice to approved or denied. A reason is required. |

Two rules worth knowing. An approver only sees the Approve, Reject, and Return buttons on invoices within their authority limit — an invoice above your limit shows no buttons, because it is not yours to decide. And an approved invoice cannot be voided; voiding exists for records ingested in error, not for reversing a decision (that is what the CFO override is for).

## Understanding the statuses

| Status | Meaning |
|---|---|
| Auto-Approved | Cleared automatically — small, fully matched, and clean. |
| Pending Approval | Waiting on an approver in the right band. |
| Pending Budget | Over the department's remaining budget; waiting on a budget decision. |
| Needs Review | The AI was not confident; a person must verify the fields. |
| Manual Review | A rule flagged it for a closer human look. |
| Warehouse Check | An invoiced quantity exceeds what was received; the warehouse must reconcile. |
| Escalated | A possible fraud signal — investigate before deciding. |
| Approved | Approved by a person. |
| Denied | Rejected, by a rule or a person. |
| Returned to Vendor | Sent back — for example, a missing purchase order. |
| Voided | Cancelled record, kept for the audit trail. |

## Administration

User accounts are managed by the CFO. A **Users** link appears in the sidebar for that role only; everyone else neither sees the link nor can reach the page.

The Users page lists everyone with their role, department, authority limit, and whether their account is active. From it, the CFO can:

- **Add a user** — enter a username, full name, role, optional department and authority limit, and an initial password. The password is stored securely (hashed), never in plain text. The new user can sign in immediately.
- **Deactivate a user** — revoke someone's access. A deactivated account cannot sign in, but the person and their entire history remain on record; reactivating restores access.

Accounts are never deleted. Because a user may have approved invoices whose audit trail names them, removing the account would break that record. Deactivation revokes access while keeping the history intact — the same principle as voiding an invoice rather than deleting it. As a safeguard, the CFO cannot deactivate their own account.

## The audit trail

Every status change is written to the invoice's history with who acted, when, and why, and can never be edited or deleted. Together with the rule results, this gives a complete, permanent record of how each invoice was handled — which is the point of the system.
