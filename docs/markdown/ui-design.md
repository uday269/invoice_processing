# User Interface Design

*Wasatch Outdoor Supply Co. — invoice processing workflow*

Thirteen screens and the navigation between them. These wireframes show structure and content, not visual styling — colour and typography are settled during build.

## Design constraints

| Constraint | Consequence |
|---|---|
| Reviewers must not switch windows (NFR-11) | Document and data appear side by side on one screen |
| Every decision is attributable (BR-05) | The signed-in user and their role appear on every page |
| Explainable decisions | Rule findings are shown with the invoice, never buried in a log |
| Role-based access (D-11) | Queues are filtered by role; users see only what they may act on |
| Server-rendered pages (C-04) | Each screen is one page load; no client-side application state |

## Screen inventory

| # | Screen | Use case | Primary actor |
|---|---|---|---|
| 1 | Sign in | — | Everyone |
| 2 | Dashboard and invoice list | UC-12 | Everyone |
| 3 | Upload invoice | UC-01 | AP Specialist |
| 4 | Intake monitor | UC-02 | AP Manager |
| 5 | Review and correct | UC-04 | AP Specialist |
| 6 | Approve | UC-06 | Approver |
| 7 | Reject | UC-06 | Approver |
| 8 | Manual review | UC-07 | Finance Specialist |
| 9 | Quantity discrepancy | UC-08 | Receiving Clerk |
| 10 | Escalated review | UC-09 | Finance Director |
| 11 | Override denial | UC-10 | CFO |
| 12 | Void invoice | UC-13 | AP Manager |
| 13 | Invoice detail and audit timeline | UC-12 | Everyone |

Return to vendor (UC-11) is an action on the manual review screen rather than a screen of its own. Reporting reuses the invoice list with a different filter.

---

## 1 — Sign in

![](../diagrams/wireframe-login.png)

Named accounts only. No shared logins, because every action in the history table has to resolve to one person.

## 2 — Dashboard and invoice list

![](../diagrams/wireframe-list.png)

The landing page for everyone. Four counts answer "what needs my attention"; the list below answers "where is invoice 4471".

Status colour is consistent across the whole system: green means the invoice will be paid, red means it will not, tan means it is waiting on a person. The same palette appears in the state diagram.

## 3 — Upload invoice

![](../diagrams/wireframe-upload.png)

Manual intake for invoices that arrive by post or outside the monitored inbox.

| Element | Purpose |
|---|---|
| Drop area | Drag or browse; accepted formats and size limit stated up front |
| Note | Optional context, such as "received by post, scanned 14 Jul" |
| Recent uploads | Confirms what happened to the last few files without leaving the page |

Stating "PDF, PNG, JPG, TIFF · 20 MB maximum" before the user picks a file prevents the rejection rather than explaining it afterwards.

## 4 — Intake monitor

![](../diagrams/wireframe-intake-monitor.png)

The automatic path made visible. Files arriving in the watched folder become invoices without anyone touching them, which is exactly why there has to be a screen showing it working.

| Element | Purpose |
|---|---|
| Counts | Ingested, rejected, awaiting scan, time since last scan |
| Folder status | Which folder, how often it is scanned, where processed files go |
| Ingestion log | Every file with its result and a plain-language reason |

The log distinguishes **rejected** (not an invoice — moved aside) from **skipped** (already archived — a duplicate file). Both are non-events, but they mean different things, and an AP Manager asking "why didn't that invoice appear" needs to tell them apart.

## 5 — Review and correct

![](../diagrams/wireframe-review.png)

The screen that makes UC-04 work, and the one Priya described — document beside the numbers instead of two windows.

| Element | Purpose |
|---|---|
| Document pane | Original invoice with zoom and page controls |
| Field list | Every extracted field, all editable (D-13) |
| Confidence column | The score for each field |
| Highlighted rows | Anything below 0.90 (D-12) |
| Source text | Under flagged fields — the text the value was read from |

The source line is the trust mechanism. "PO number: PO-8812, confidence 0.71" says something is uncertain. *matched "P0-8812" in header* says **why** — a zero read as the letter O. The reviewer confirms or corrects in seconds rather than hunting through the document.

Every field is editable, not only flagged ones. A confidently wrong value is more dangerous than an uncertain one, because nothing downstream will catch it.

## 6 — Approve

![](../diagrams/wireframe-approval.png)

| Element | Purpose |
|---|---|
| Discount banner | Deadline and amount saved, when PAY-03 found terms |
| Summary | Vendor, PO and receiving match, total, and the approver's own limit |
| Rule findings | Every result with its reason |
| Approve / Reject | Rejection opens the screen below |

Three deliberate choices.

**The discount banner is at the top.** Burying it below the fold is how the current 20% miss rate happens.

**The approver's limit sits beside the total.** If the invoice exceeds it, approve is unavailable and the screen names the correct band.

**Findings are listed even when everything passed.** "18 passed, 0 failed" tells the approver the checks ran. Showing findings only on failure gives no signal on a clean invoice.

## 7 — Reject

![](../diagrams/wireframe-reject.png)

A separate screen rather than a dialog, because rejection is consequential and the reason is mandatory.

| Element | Purpose |
|---|---|
| Consequence panel | What is being rejected, and that the vendor will be notified |
| Category | Structured reason, so rejections can be counted and analysed |
| Explanation | Free text the vendor will read |

Category plus free text serves two audiences at once. The category makes rejection reasons countable — if a third of rejections cite price variance, that is a vendor conversation. The free text tells this particular vendor what to fix.

## 8 — Manual review

![](../diagrams/wireframe-manual-review.png)

| Element | Purpose |
|---|---|
| Trigger panel | Exactly which rules routed the invoice here, with their detail |
| Resolution | Approve, deny, or return to vendor |
| Finding | Required note recording what was discovered |

"All other rules passed" is stated explicitly. A specialist seeing three flagged rules needs to know whether that is the complete picture.

## 9 — Quantity discrepancy

![](../diagrams/wireframe-warehouse.png)

The only screen built around a comparison rather than a document.

Invoice lines sit beside receiving lines with the difference computed, and the mismatched line is highlighted. The clerk answers one question: was the receiving record wrong, or was the shipment short? Each answer has a different consequence, stated next to the button — correcting the record re-runs the rules, confirming the shortfall sends the invoice to manual review.

## 10 — Escalated review

![](../diagrams/wireframe-escalated.png)

| Element | Purpose |
|---|---|
| Indicators | Which fraud rules fired |
| Evidence | The specific finding — "changed 12 days ago", "31% above PO-7690" |
| Finding | Required note recording what was checked |
| Approve / Deny | Both available |

Evidence beneath each indicator is what makes this screen usable. "Vendor banking details changed recently" is an alarm. "Changed 12 days ago, previous account on file since 2021" is something a Finance Director can act on.

The screen states plainly that a flag is a request for judgement, not a denial, and that most escalations are approved. The indicators are deliberately over-sensitive; without that note the screen would read as an accusation.

## 11 — Override denial

![](../diagrams/wireframe-override.png)

The highest-consequence action in the system, and the most constrained.

| Element | Purpose |
|---|---|
| Denial panel | The rule, the date, and the amount, shown before anything else |
| Signed document | Attached as evidence |
| Business reason | Typed by the CFO |

The CFO signs in and performs this personally (D-10). An uploaded PDF proves a file was uploaded, not who decided. The screen states that the original denial stays on the record permanently — an override adds to the history, it does not replace it.

## 12 — Void invoice

![](../diagrams/wireframe-void.png)

There is no delete anywhere in the system. Voiding removes an invoice from working queues and leaves the record searchable forever, which the screen says in as many words. Approved invoices cannot be voided at all.

## 13 — Invoice detail and audit timeline

![](../diagrams/wireframe-audit.png)

Every state change with time, actor, and reason, oldest first. System actions and human actions appear in the same list, distinguished by who acted.

This is the answer to "who touched this and when", and it is the only screen an auditor needs. It changes nothing — opening it is not an event.

## Navigation

![](../diagrams/navigation-flow.png)

Every path starts at the dashboard. Each queue leads to one working screen and returns when the work is done.

| From | To | Who |
|---|---|---|
| Dashboard | Review queue → Review and correct | AP Specialist, AP Manager |
| Dashboard | Approval queue → Approve or Reject | Any approver |
| Dashboard | Exception queues → Manual review, Quantity discrepancy, Escalated | Finance Specialist, Receiving Clerk, Finance Director |
| Dashboard | Search → Invoice detail → Audit timeline | Everyone |

Queues are filtered by role, so a Receiving Clerk sees only quantity discrepancies. The filtering happens in the service layer — hiding a link is not access control, so guessing another queue's URL is refused there too.

## Layout reuse

Thirteen screens use five layouts.

| Layout | Screens |
|---|---|
| List with filters | Dashboard, exception queues, aging report |
| Document beside data | Review, approve, reject, manual review, escalated |
| Comparison table | Quantity discrepancy |
| Form with consequence panel | Upload, override, void |
| Timeline | Audit history |

That is a design goal, not a coincidence. A system where every screen is bespoke is one nobody learns quickly and nobody maintains cheaply.

## Accessibility

| Requirement | Approach |
|---|---|
| Colour is never the only signal | Status shows a word as well as a colour; flagged fields carry a text label |
| Keyboard navigation | Tab order follows reading order; review fields reachable without a mouse |
| Contrast | Text meets WCAG AA against its background |
| Error messages | State what is wrong and what to do (NFR-12) |

The first line matters most on the review screen, where roughly one man in twelve cannot reliably distinguish the tan highlight. The confidence score and source text carry the same information in words.
