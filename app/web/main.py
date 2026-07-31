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
from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from app.models.operational import InvoiceLine, InvoiceStatusHistory, RuleEvaluation
from fastapi import HTTPException
from app.services import actions
from app.services.actions import ActionError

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


@app.get("/")
def home(request: Request):
    target = "/invoices" if request.session.get("user_id") else "/login"
    return RedirectResponse(target, status_code=303)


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

def available_actions(invoice, user):
    """Which action buttons this user may see for this invoice, given its state."""
    out = []
    if invoice.status in actions.DECISION_STATES and actions.can_decide(user, invoice):
        out += ["approve", "reject", "return"]
    if invoice.status in actions.REWORK_STATES:
        out += ["reevaluate"]
    if user.role == "ap_manager" and invoice.status not in ("approved", "auto_approved", "voided"):
        out += ["void"]
    if user.role == "cfo" and invoice.status != "voided":
        out += ["override"]
    return out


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