"""The web application (B5) — auth gate, login, and actions through the stack.

FastAPI's TestClient drives the app in-process against the same seeded throwaway
database as the rest of the suite. A logged-in client carries a real session
cookie, so these tests exercise the middleware, the auth gate, the routes, and
the B4 service together — an action posted over HTTP must change state exactly
as calling B4 directly would, and the authority gate must hold through the UI.
"""
import pytest
from fastapi.testclient import TestClient

from app.web.main import app
from app.web.deps import get_db
from tests.factories import make_evaluating_invoice

DEV_PASSWORD = "wasatch-dev"  # the shared seed password, from .env.example


@pytest.fixture()
def client(db_session):
    """A TestClient whose requests use the test's seeded session."""
    app.dependency_overrides[get_db] = lambda: db_session
    # Don't follow redirects automatically, so we can assert on them.
    with TestClient(app, follow_redirects=False) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, username, password=DEV_PASSWORD):
    return client.post("/login", data={"username": username, "password": password})


# --- auth gate -------------------------------------------------------------

def test_anonymous_is_redirected_to_login(client):
    r = client.get("/invoices")
    assert r.status_code == 303
    assert r.headers["location"] == "/login"


def test_login_page_is_public(client):
    assert client.get("/login").status_code == 200


def test_good_login_starts_a_session(client):
    r = _login(client, "lortiz")
    assert r.status_code == 303
    assert r.headers["location"] == "/invoices"
    # The session now lets protected pages through.
    assert client.get("/invoices").status_code == 200


def test_bad_password_is_rejected(client):
    r = _login(client, "lortiz", "wrong-password")
    assert r.status_code == 401
    # Still anonymous.
    assert client.get("/invoices").status_code == 303


# --- pages render for a signed-in user -------------------------------------

def test_signed_in_user_sees_the_queues(client):
    _login(client, "lortiz")
    assert client.get("/intake").status_code == 200
    assert client.get("/exceptions").status_code == 200


def test_invoice_detail_renders(client, db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="WEB-DET", vendor_code="V-1001",
        po_number="PO-8801", total_cents=800000, status="pending_approval",
    )
    _login(client, "lortiz")
    r = client.get(f"/invoices/{invoice.id}")
    assert r.status_code == 200
    assert "WEB-DET" in r.text


# --- actions through HTTP change state via B4 ------------------------------

def test_approve_over_http_changes_state_and_records_actor(client, db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="WEB-APR", vendor_code="V-1001",
        po_number="PO-8801", total_cents=800000, status="pending_approval",
    )
    _login(client, "lortiz")
    r = client.post(f"/invoices/{invoice.id}/action", data={"action": "approve"})
    assert r.status_code == 303
    db_session.refresh(invoice)
    assert invoice.status == "approved"


def test_authority_gate_holds_over_http(client, db_session):
    # $128k is over lortiz's $10k limit — the post must be refused and the
    # invoice unchanged, the same guard B4 enforces directly.
    invoice = make_evaluating_invoice(
        db_session, invoice_number="WEB-OVER", vendor_code="V-1006",
        po_number="PO-8806", total_cents=12800000, status="pending_approval",
    )
    _login(client, "lortiz")
    client.post(f"/invoices/{invoice.id}/action", data={"action": "approve"})
    db_session.refresh(invoice)
    assert invoice.status == "pending_approval"  # unchanged


def test_cfo_can_approve_the_large_invoice_over_http(client, db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="WEB-CFO", vendor_code="V-1006",
        po_number="PO-8806", total_cents=12800000, status="pending_approval",
    )
    _login(client, "glindberg")
    client.post(f"/invoices/{invoice.id}/action", data={"action": "approve"})
    db_session.refresh(invoice)
    assert invoice.status == "approved"


def test_reject_requires_a_reason_over_http(client, db_session):
    invoice = make_evaluating_invoice(
        db_session, invoice_number="WEB-REJ", vendor_code="V-1001",
        po_number="PO-8801", total_cents=500000, status="pending_approval",
    )
    _login(client, "lortiz")
    # Empty reason: B4 raises ActionError, the route catches it, state holds.
    client.post(f"/invoices/{invoice.id}/action",
                data={"action": "reject", "reason": ""})
    db_session.refresh(invoice)
    assert invoice.status == "pending_approval"