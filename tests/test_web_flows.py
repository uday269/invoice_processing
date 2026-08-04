"""Upload, review, dashboard, and file-serving routes (the AI-upload feature).

The pipeline and rule engine are already covered elsewhere, so the upload tests
mock process_pdf and check the route's own job: reject bad files, create and
advance a good one, redirect correctly. Review, dashboard, and file-serving run
end to end against the seeded throwaway database. Everything uses the stub — no
Gemini call — so the suite stays free and offline regardless of .env.
"""
import os

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.extraction.pipeline import ProcessResult
from app.models.operational import Invoice
from app.web.deps import get_db
from app.web.main import app
from tests.factories import make_evaluating_invoice

DEV_PASSWORD = "wasatch-dev"


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app, follow_redirects=False) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, username, password=DEV_PASSWORD):
    return client.post("/login", data={"username": username, "password": password})


# --- upload: file guards ---------------------------------------------------

def test_upload_rejects_non_pdf(client):
    _login(client, "lortiz")
    r = client.post("/upload", files={"file": ("note.txt", b"hello", "text/plain")})
    assert r.status_code == 400


def test_upload_rejects_oversized(client, monkeypatch):
    monkeypatch.setattr("app.web.main.MAX_UPLOAD_BYTES", 10)
    _login(client, "lortiz")
    r = client.post("/upload", files={"file": ("big.pdf", b"x" * 50, "application/pdf")})
    assert r.status_code == 400


# --- upload: orchestration (pipeline mocked) -------------------------------

def test_upload_creates_and_advances_invoice(client, db_session, monkeypatch):
    def fake(path, session):
        inv = make_evaluating_invoice(
            session, invoice_number="UP-OK", vendor_code="V-1001",
            po_number="PO-8801", total_cents=78000)
        return ProcessResult("evaluating", inv.id, "processed")

    monkeypatch.setattr("app.web.main.process_pdf", fake)
    _login(client, "lortiz")
    r = client.post("/upload", files={"file": ("invoice.pdf", b"%PDF-1.4 x", "application/pdf")})
    assert r.status_code == 303
    assert r.headers["location"].startswith("/invoices/")


def test_upload_duplicate_redirects_to_existing(client, db_session, monkeypatch):
    existing = make_evaluating_invoice(
        db_session, invoice_number="DUP-X", vendor_code="V-1001",
        po_number="PO-8801", total_cents=78000, status="approved")

    def fake(path, session):
        return ProcessResult("duplicate", existing.id, f"Duplicate of invoice {existing.id}")

    monkeypatch.setattr("app.web.main.process_pdf", fake)
    _login(client, "lortiz")
    r = client.post("/upload", files={"file": ("dup.pdf", b"%PDF x", "application/pdf")})
    assert r.status_code == 303
    assert r.headers["location"] == f"/invoices/{existing.id}"


# --- review ----------------------------------------------------------------

def test_review_form_renders_for_needs_review(client, db_session):
    inv = make_evaluating_invoice(
        db_session, invoice_number="RV-1", vendor_code="V-1001",
        po_number="PO-8801", total_cents=78000, status="needs_review")
    _login(client, "lortiz")
    r = client.get(f"/invoices/{inv.id}/review")
    assert r.status_code == 200
    assert "Review" in r.text


def test_review_refused_when_not_awaiting_review(client, db_session):
    inv = make_evaluating_invoice(
        db_session, invoice_number="RV-2", vendor_code="V-1001",
        po_number="PO-8801", total_cents=78000, status="pending_approval")
    _login(client, "lortiz")
    r = client.get(f"/invoices/{inv.id}/review")
    assert r.status_code == 303  # bounced back to the invoice


def test_review_applies_corrections_and_reevaluates(client, db_session):
    inv = make_evaluating_invoice(
        db_session, invoice_number="RV-3", vendor_code="V-1001",
        po_number="PO-8801", total_cents=None, status="needs_review")
    _login(client, "lortiz")
    r = client.post(f"/invoices/{inv.id}/review", data={
        "invoice_number": "RV-3", "invoice_date": "2026-06-15",
        "vendor_name": "Alpine Peak Equipment", "po_number": "PO-8801",
        "subtotal": "738.00", "freight": "30.00", "tax": "12.00",
        "total": "780.00", "payment_terms": "Net 30",
    })
    assert r.status_code == 303
    db_session.refresh(inv)
    assert inv.status != "needs_review"   # it moved on
    assert inv.total_cents == 78000       # the correction stuck


# --- dashboard -------------------------------------------------------------

def test_dashboard_renders(client, db_session):
    make_evaluating_invoice(
        db_session, invoice_number="DASH-1", vendor_code="V-1001",
        po_number="PO-8801", total_cents=500000, status="pending_approval")
    _login(client, "lortiz")
    r = client.get("/")
    assert r.status_code == 200
    assert "needs attention" in r.text.lower()


# --- file serving ----------------------------------------------------------

def test_invoice_file_is_served(client, db_session):
    inv = make_evaluating_invoice(
        db_session, invoice_number="FILE-1", vendor_code="V-1001",
        po_number="PO-8801", total_cents=78000)
    os.makedirs(settings.archive_dir, exist_ok=True)
    with open(os.path.join(settings.archive_dir, "file-1.pdf"), "wb") as f:
        f.write(b"%PDF-1.4 dummy")
    inv.source_file = "file-1.pdf"
    db_session.commit()
    _login(client, "lortiz")
    r = client.get(f"/invoices/{inv.id}/file")
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"


def test_invoice_file_missing_is_404(client, db_session):
    inv = make_evaluating_invoice(
        db_session, invoice_number="FILE-2", vendor_code="V-1001",
        po_number="PO-8801", total_cents=78000)
    inv.source_file = "nonexistent.pdf"
    db_session.commit()
    _login(client, "lortiz")
    r = client.get(f"/invoices/{inv.id}/file")
    assert r.status_code == 404
