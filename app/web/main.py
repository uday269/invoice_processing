"""The invoice processing web application (FastAPI + server-rendered Jinja2).

This module wires the app together and owns authentication. Every page that
shows or changes an invoice depends on require_user, so nothing is reachable
without a signed-in session. Actions on invoices go through the B4 service, never
by writing status here — the routes for those are added on top of this skeleton.
"""
from __future__ import annotations

import os
from pathlib import Path

import bcrypt
from app.models.reference import AppUser, Department
from app.models.reference import ROLES
from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from app.models.operational import InvoiceLine, InvoiceStatusHistory, RuleEvaluation
from fastapi import HTTPException
from app.services import actions
from app.services.actions import ActionError
from sqlalchemy.exc import IntegrityError

from app.models.operational import ExtractedField
from app.models.reference import PurchaseOrder
from app.extraction.pipeline import to_cents, normalize_po

import datetime
import shutil

from fastapi import File, UploadFile

from app.config import settings
from app.extraction.pipeline import process_pdf
from app.rules.engine import evaluate_invoice
from app.models.reference import AppUser
from app.web.deps import NotAuthenticated, get_db, require_user

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
def _money(cents):
       return f"${cents / 100:,.2f}" if cents is not None else "—"



templates.env.globals["money"] = _money

app = FastAPI(title="Wasatch Invoice Processing")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ.get("SESSION_SECRET", "dev-secret-change-me"),
)


@app.exception_handler(NotAuthenticated)
async def _to_login(request: Request, exc: NotAuthenticated):
    return RedirectResponse("/login", status_code=303)



@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    return templates.TemplateResponse(request, "login.html", {"error": None})


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...),
          db=Depends(get_db)):
    user = db.query(AppUser).filter_by(username=username, is_active=1).first()
    if user and bcrypt.checkpw(password.encode(), user.password_hash.encode()):
        request.session["user_id"] = user.id
        return RedirectResponse("/invoices", status_code=303)
    return templates.TemplateResponse(
        request, "login.html",
        {"error": "Invalid username or password."},
        status_code=401,
    )

@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login", status_code=303)


from sqlalchemy import case

from app.models.operational import Invoice
from app.models.reference import Vendor

# Human-readable labels and a display order for the fifteen states.
STATUS_LABELS = {
    "received": "Received", "extracting": "Extracting", "needs_review": "Needs Review",
    "extraction_failed": "Extraction Failed", "evaluating": "Evaluating",
    "auto_approved": "Auto-Approved", "pending_approval": "Pending Approval",
    "pending_budget": "Pending Budget", "manual_review": "Manual Review",
    "warehouse_check": "Warehouse Check", "escalated": "Escalated",
    "approved": "Approved", "denied": "Denied",
    "returned_to_vendor": "Returned to Vendor", "voided": "Voided",
}
# Which states are "open work" vs closed, for the filter and the row colour.
OPEN_STATES = {
    "needs_review", "evaluating", "pending_approval", "pending_budget",
    "manual_review", "warehouse_check", "escalated",
}

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB (UC-01)


def _move_file(path, target_dir):
    """Move a processed upload out of the inbox, mirroring the inbox processor."""
    from pathlib import Path
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    dest = target / Path(path).name
    if dest.exists():
        dest.unlink()
    shutil.move(str(path), str(dest))

def available_actions(invoice, user):
    """Which action buttons this user may see for this invoice, given its state."""
    out = []
    if invoice.status in actions.DECISION_STATES and actions.can_decide(user, invoice):
        out += ["approve", "reject", "return"]
    if invoice.status in actions.REWORK_STATES:
        out += ["reevaluate"]
    if user.role in ("ap_manager", "cfo") and invoice.status not in ("approved", "auto_approved", "voided"):
        out += ["void"]
    if user.role == "cfo" and invoice.status != "voided":
        out += ["override"]
    return out

from sqlalchemy import func

def require_cfo(user):
    """User administration is the CFO's alone."""
    from app.web.deps import NotAuthenticated
    if user.role != "cfo":
        raise NotAuthenticated()  # sends non-CFOs back to a safe page

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request, user: AppUser = Depends(require_user), db=Depends(get_db)):
    # Count invoices by status, and sum the money awaiting a decision.
    counts = dict(db.query(Invoice.status, func.count(Invoice.id))
                  .group_by(Invoice.status).all())

    def n(*statuses):
        return sum(counts.get(s, 0) for s in statuses)

    awaiting_cents = (db.query(func.coalesce(func.sum(Invoice.total_cents), 0))
                      .filter(Invoice.status.in_(
                          ["pending_approval", "pending_budget", "manual_review", "escalated"]))
                      .scalar())

    cards = [
        {"label": "Needs review", "count": n("needs_review"),
         "sub": "AI wasn't sure — a human check", "status": "needs_review", "href": "/intake"},
        {"label": "Pending approval", "count": n("pending_approval"),
         "sub": "Waiting on an approver", "status": "pending_approval", "href": "/exceptions"},
        {"label": "Escalated", "count": n("escalated"),
         "sub": "Possible fraud — investigate", "status": "escalated", "href": "/exceptions"},
        {"label": "Manual review", "count": n("manual_review", "warehouse_check"),
         "sub": "Flagged for a closer look", "status": "manual_review", "href": "/exceptions"},
        {"label": "Pending budget", "count": n("pending_budget"),
         "sub": "Over the department budget", "status": "pending_budget", "href": "/exceptions"},
        {"label": "Cleared", "count": n("approved", "auto_approved"),
         "sub": "Approved and done", "status": "approved", "href": "/invoices?status=approved"},
    ]

    # A few most-recent invoices for a glance at activity.
    recent = (db.query(Invoice, Vendor)
              .outerjoin(Vendor, Invoice.vendor_id == Vendor.id)
              .order_by(Invoice.id.desc()).limit(6).all())
    recent_rows = [{
        "id": inv.id, "number": inv.invoice_number, "vendor": vendor.name if vendor else "—",
        "total": inv.total_cents, "status": inv.status,
        "status_label": STATUS_LABELS.get(inv.status, inv.status),
    } for inv, vendor in recent]

    return templates.TemplateResponse(request, "dashboard.html", {
        "user": user, "cards": cards, "awaiting_cents": awaiting_cents,
        "total_invoices": sum(counts.values()), "recent": recent_rows,
    })

@app.get("/invoices", response_class=HTMLResponse)
def invoice_list(request: Request, user: AppUser = Depends(require_user),
                 db=Depends(get_db), status: str | None = None, q: str | None = None):
    query = db.query(Invoice, Vendor).outerjoin(Vendor, Invoice.vendor_id == Vendor.id)
    if status == "open":
        query = query.filter(Invoice.status.in_(OPEN_STATES))
    elif status and status in STATUS_LABELS:
        query = query.filter(Invoice.status == status)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(Invoice.invoice_number.ilike(like))

    rows = [
        {
            "id": inv.id,
            "number": inv.invoice_number,
            "vendor": vendor.name if vendor else "—",
            "total": inv.total_cents,
            "status": inv.status,
            "status_label": STATUS_LABELS.get(inv.status, inv.status),
            "is_open": inv.status in OPEN_STATES,
        }
        for inv, vendor in query.order_by(Invoice.id.desc()).all()
    ]
    return templates.TemplateResponse(request, "invoice_list.html", {
        "user": user, "rows": rows,
        "status": status or "", "q": q or "",
        "status_labels": STATUS_LABELS,
    })


@app.get("/invoices/{invoice_id}", response_class=HTMLResponse)
def invoice_detail(invoice_id: int, request: Request,
                   user: AppUser = Depends(require_user), db=Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        return templates.TemplateResponse(
            request, "not_found.html", {"user": user}, status_code=404)

    vendor = db.get(Vendor, invoice.vendor_id) if invoice.vendor_id else None
    lines = (db.query(InvoiceLine)
             .filter_by(invoice_id=invoice_id)
             .order_by(InvoiceLine.line_number).all())
    rules = (db.query(RuleEvaluation)
             .filter_by(invoice_id=invoice_id)
             .order_by(RuleEvaluation.id).all())
    history = (db.query(InvoiceStatusHistory)
               .filter_by(invoice_id=invoice_id)
               .order_by(InvoiceStatusHistory.id).all())

    actor_ids = {h.actor_id for h in history if h.actor_id}
    actors = {u.id: u.full_name for u in
              db.query(AppUser).filter(AppUser.id.in_(actor_ids)).all()} if actor_ids else {}
    


    flash = request.session.pop("flash", None)
    flash_error = request.session.pop("flash_error", None)

    return templates.TemplateResponse(request, "invoice_detail.html", {
        "user": user, "invoice": invoice, "vendor": vendor,
        "lines": lines, "rules": rules, "history": history, "actors": actors,
        "status_label": STATUS_LABELS.get(invoice.status, invoice.status),
        "actions": available_actions(invoice, user),
        "flash": flash, "flash_error": flash_error,
    })

@app.post("/invoices/{invoice_id}/action")
def invoice_action(invoice_id: int, request: Request,
                   user: AppUser = Depends(require_user), db=Depends(get_db),
                   action: str = Form(...), reason: str = Form("")):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404)
    try:
        if action == "approve":
            actions.approve(db, invoice, user)
            msg = "Invoice approved."
        elif action == "reject":
            actions.reject(db, invoice, user, reason)
            msg = "Invoice rejected."
        elif action == "return":
            actions.return_to_vendor(db, invoice, user, reason)
            msg = "Invoice returned to the vendor."
        elif action == "reevaluate":
            actions.send_for_reevaluation(db, invoice, user)
            msg = "Sent back to the engine for re-evaluation."
        elif action == "void":
            actions.void(db, invoice, user, reason)
            msg = "Invoice voided."
        elif action in ("override_approved", "override_denied"):
            decision = action.split("_")[1]
            actions.override(db, invoice, user, decision, reason)
            msg = f"Decision overridden to {decision}."
        else:
            msg = "Unknown action."
        request.session["flash"] = msg
    except ActionError as e:
        request.session["flash_error"] = str(e)
    return RedirectResponse(f"/invoices/{invoice_id}", status_code=303)

@app.get("/upload", response_class=HTMLResponse)
def upload_form(request: Request, user: AppUser = Depends(require_user)):
    error = request.session.pop("flash_error", None)
    return templates.TemplateResponse(request, "upload.html", {"user": user, "error": error})


@app.post("/upload")
def upload_invoice(request: Request, user: AppUser = Depends(require_user),
                   db=Depends(get_db), file: UploadFile = File(...)):
    from pathlib import Path

    filename = Path(file.filename or "").name
    if not filename.lower().endswith(".pdf"):
        return templates.TemplateResponse(request, "upload.html",
            {"user": user, "error": "File type not supported — upload a PDF."},
            status_code=400)

    content = file.file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        return templates.TemplateResponse(request, "upload.html",
            {"user": user, "error": "File too large (limit 20 MB)."},
            status_code=400)

    # Stage the file in the inbox, then process it through the real pipeline.
    inbox = Path(settings.inbox_dir)
    inbox.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    saved = inbox / f"{stamp}_{filename}"
    saved.write_bytes(content)

    try:
        result = process_pdf(saved, db)
    except Exception as exc:  # unreadable file, OCR unavailable, etc.
        db.rollback()
        _move_file(saved, settings.rejected_dir)
        return templates.TemplateResponse(request, "upload.html",
            {"user": user, "error": f"Could not read the invoice: {exc}"},
            status_code=400)

    # A cleanly-extracted invoice goes straight on to the rule engine.
    if result.outcome == "evaluating" and result.invoice_id:
        evaluate_invoice(db, db.get(Invoice, result.invoice_id))

    # File housekeeping: successes to archive, rejects to rejected.
    if result.outcome in ("extraction_failed", "duplicate"):
        _move_file(saved, settings.rejected_dir)
    else:
        _move_file(saved, settings.archive_dir)

    if result.invoice_id:
        request.session["flash"] = f"Uploaded and processed ({result.message})."
        return RedirectResponse(f"/invoices/{result.invoice_id}", status_code=303)

    request.session["flash_error"] = result.message or "The file could not be processed."
    return RedirectResponse("/upload", status_code=303)

# Header fields a reviewer can correct, in display order.
_REVIEW_FIELDS = [
    ("invoice_number", "Invoice number"),
    ("invoice_date", "Invoice date (YYYY-MM-DD)"),
    ("vendor_name", "Vendor name"),
    ("po_number", "PO number"),
    ("subtotal", "Subtotal"),
    ("freight", "Freight"),
    ("tax", "Tax"),
    ("total", "Total"),
    ("payment_terms", "Payment terms"),
]


@app.get("/invoices/{invoice_id}/review", response_class=HTMLResponse)
def review_form(invoice_id: int, request: Request,
                user: AppUser = Depends(require_user), db=Depends(get_db)):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        return templates.TemplateResponse(request, "not_found.html",
                                          {"user": user}, status_code=404)
    if invoice.status != "needs_review":
        request.session["flash_error"] = "This invoice is not awaiting review."
        return RedirectResponse(f"/invoices/{invoice_id}", status_code=303)

    fields = {f.field_name: f for f in
              db.query(ExtractedField).filter_by(invoice_id=invoice_id).all()}
    vendor = db.get(Vendor, invoice.vendor_id) if invoice.vendor_id else None
    po = db.get(PurchaseOrder, invoice.purchase_order_id) if invoice.purchase_order_id else None

    def dollars(cents):
        return f"{cents / 100:.2f}" if cents is not None else ""

    number = invoice.invoice_number
    prefill = {
        "invoice_number": "" if number in (None, "(unreadable)") else number,
        "invoice_date": invoice.invoice_date or "",
        "vendor_name": vendor.name if vendor else fields.get("vendor_name").value_raw
                       if "vendor_name" in fields else "",
        "po_number": po.po_number if po else fields.get("po_number").value_raw
                     if "po_number" in fields else "",
        "subtotal": dollars(invoice.subtotal_cents),
        "freight": dollars(invoice.freight_cents),
        "tax": dollars(invoice.tax_cents),
        "total": dollars(invoice.total_cents),
        "payment_terms": invoice.payment_terms or "",
    }
    return templates.TemplateResponse(request, "review.html", {
        "user": user, "invoice": invoice, "fields": fields,
        "prefill": prefill, "specs": _REVIEW_FIELDS,
    })


@app.post("/invoices/{invoice_id}/review")
def review_submit(invoice_id: int, request: Request,
                  user: AppUser = Depends(require_user), db=Depends(get_db),
                  invoice_number: str = Form(""), invoice_date: str = Form(""),
                  vendor_name: str = Form(""), po_number: str = Form(""),
                  subtotal: str = Form(""), freight: str = Form(""),
                  tax: str = Form(""), total: str = Form(""),
                  payment_terms: str = Form("")):
    invoice = db.get(Invoice, invoice_id)
    if invoice is None:
        raise HTTPException(status_code=404)
    if invoice.status != "needs_review":
        request.session["flash_error"] = "This invoice is not awaiting review."
        return RedirectResponse(f"/invoices/{invoice_id}", status_code=303)

    # Apply corrected header values.
    invoice.invoice_number = invoice_number.strip() or "(unreadable)"
    invoice.invoice_date = invoice_date.strip() or None
    invoice.subtotal_cents = to_cents(subtotal)
    invoice.freight_cents = to_cents(freight)
    invoice.tax_cents = to_cents(tax)
    invoice.total_cents = to_cents(total)
    invoice.payment_terms = payment_terms.strip() or None

    # Re-resolve vendor and PO from the corrected text.
    name = vendor_name.strip()
    vendor = db.query(Vendor).filter(Vendor.name == name).first() if name else None
    invoice.vendor_id = vendor.id if vendor else None
    po_norm = normalize_po(po_number)
    po = db.query(PurchaseOrder).filter(PurchaseOrder.po_number == po_norm).first() if po_norm else None
    invoice.purchase_order_id = po.id if po else None

    # Record each real change against its extracted field, for the audit trail.
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    submitted = dict(invoice_number=invoice_number, invoice_date=invoice_date,
                     vendor_name=vendor_name, po_number=po_number, subtotal=subtotal,
                     freight=freight, tax=tax, total=total, payment_terms=payment_terms)
    rows = {f.field_name: f for f in
            db.query(ExtractedField).filter_by(invoice_id=invoice_id).all()}
    for field_name, value in submitted.items():
        row = rows.get(field_name)
        if row is not None and (value or "").strip() != (row.value_raw or "").strip():
            row.corrected_value = value.strip()
            row.corrected_by = user.id
            row.corrected_at = now

    # Hand the corrected invoice back to the engine.
    invoice.status = "evaluating"
    db.add(InvoiceStatusHistory(
        invoice_id=invoice.id, from_status="needs_review", to_status="evaluating",
        actor_id=user.id, reason="Reviewed and corrected", occurred_at=now,
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        request.session["flash_error"] = "That invoice number already exists for this vendor."
        return RedirectResponse(f"/invoices/{invoice_id}/review", status_code=303)

    outcome = evaluate_invoice(db, invoice)
    request.session["flash"] = f"Corrections applied and re-evaluated: {outcome.replace('_', ' ')}."
    return RedirectResponse(f"/invoices/{invoice_id}", status_code=303)

from fastapi.responses import FileResponse

@app.get("/admin/users", response_class=HTMLResponse)
def users_list(request: Request, user: AppUser = Depends(require_user), db=Depends(get_db)):
    require_cfo(user)
    users = db.query(AppUser).order_by(AppUser.is_active.desc(), AppUser.full_name).all()
    depts = {d.id: d.name for d in db.query(Department).all()}
    flash = request.session.pop("flash", None)
    flash_error = request.session.pop("flash_error", None)
    return templates.TemplateResponse(request, "users.html", {
        "user": user, "users": users, "depts": depts, "roles": ROLES,
        "departments": db.query(Department).order_by(Department.name).all(),
        "flash": flash, "flash_error": flash_error,
    })


@app.post("/admin/users")
def user_create(request: Request, user: AppUser = Depends(require_user), db=Depends(get_db),
                username: str = Form(...), full_name: str = Form(...), role: str = Form(...),
                department_id: str = Form(""), authority_limit: str = Form(""),
                password: str = Form(...)):
    require_cfo(user)
    username = username.strip()
    if not username or not full_name.strip() or role not in ROLES:
        request.session["flash_error"] = "Username, full name, and a valid role are required."
        return RedirectResponse("/admin/users", status_code=303)
    if not password.strip():
        request.session["flash_error"] = "A password is required."
        return RedirectResponse("/admin/users", status_code=303)
    if db.query(AppUser).filter_by(username=username).first():
        request.session["flash_error"] = f"Username '{username}' is already taken."
        return RedirectResponse("/admin/users", status_code=303)

    limit_cents = None
    if authority_limit.strip():
        limit_cents = to_cents(authority_limit)

    db.add(AppUser(
        username=username, full_name=full_name.strip(),
        email=f"{username}@wasatch.example",
        password_hash=bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode(),
        role=role,
        authority_limit_cents=limit_cents,
        department_id=int(department_id) if department_id.strip() else None,
        is_active=1,
    ))
    db.commit()
    request.session["flash"] = f"Added user {username}."
    return RedirectResponse("/admin/users", status_code=303)


@app.post("/admin/users/{user_id}/toggle")
def user_toggle(user_id: int, request: Request, user: AppUser = Depends(require_user),
                db=Depends(get_db)):
    require_cfo(user)
    target = db.get(AppUser, user_id)
    if target is None:
        raise HTTPException(status_code=404)
    if target.id == user.id:
        request.session["flash_error"] = "You cannot deactivate your own account."
        return RedirectResponse("/admin/users", status_code=303)
    target.is_active = 0 if target.is_active else 1
    db.commit()
    request.session["flash"] = (
        f"{target.full_name} is now {'active' if target.is_active else 'deactivated'}.")
    return RedirectResponse("/admin/users", status_code=303)

@app.get("/invoices/{invoice_id}/file")
def invoice_file(invoice_id: int, user: AppUser = Depends(require_user), db=Depends(get_db)):
    from pathlib import Path
    invoice = db.get(Invoice, invoice_id)
    if invoice is None or not invoice.source_file:
        raise HTTPException(status_code=404)

    # The file was moved to archive/rejected after processing; find it by name.
    name = Path(invoice.source_file).name
    for folder in (settings.archive_dir, settings.inbox_dir, settings.rejected_dir):
        candidate = Path(folder) / name
        if candidate.exists():
            return FileResponse(str(candidate), media_type="application/pdf")
    raise HTTPException(status_code=404, detail="Stored file not found.")


INTAKE_STATES = ["received", "extracting", "needs_review", "extraction_failed", "evaluating"]
EXCEPTION_STATES = ["escalated", "manual_review", "warehouse_check", "pending_budget", "pending_approval"]


def _rows_for(db, statuses):
    """Invoice rows for a set of statuses, newest first, with vendor name resolved."""
    q = (db.query(Invoice, Vendor)
         .outerjoin(Vendor, Invoice.vendor_id == Vendor.id)
         .filter(Invoice.status.in_(statuses))
         .order_by(Invoice.id.desc()))
    return [
        {
            "id": inv.id, "number": inv.invoice_number,
            "vendor": vendor.name if vendor else "—",
            "total": inv.total_cents, "status": inv.status,
            "status_label": STATUS_LABELS.get(inv.status, inv.status),
        }
        for inv, vendor in q.all()
    ]


@app.get("/intake", response_class=HTMLResponse)
def intake_monitor(request: Request, user: AppUser = Depends(require_user), db=Depends(get_db)):
    rows = _rows_for(db, INTAKE_STATES)
    return templates.TemplateResponse(request, "queue.html", {
        "user": user, "title": "Intake monitor",
        "blurb": "Invoices moving through extraction and validation, before they reach a decision.",
        "groups": [{"label": STATUS_LABELS[s], "rows": [r for r in rows if r["status"] == s]}
                   for s in INTAKE_STATES],
        "any_rows": bool(rows),
    })


@app.get("/exceptions", response_class=HTMLResponse)
def exceptions_queue(request: Request, user: AppUser = Depends(require_user), db=Depends(get_db)):
    rows = _rows_for(db, EXCEPTION_STATES)
    return templates.TemplateResponse(request, "queue.html", {
        "user": user, "title": "Exceptions",
        "blurb": "Invoices waiting on a person — review, investigation, or approval.",
        "groups": [{"label": STATUS_LABELS[s], "rows": [r for r in rows if r["status"] == s]}
                   for s in EXCEPTION_STATES],
        "any_rows": bool(rows),
    })