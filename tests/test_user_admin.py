"""User administration routes (CFO only) — add and deactivate users.

Deactivating keeps the person and their history; only their sign-in is revoked.
Every write is bcrypt-hashed like the seed. These run on the seeded throwaway
database through the real routes, so the CFO gate, the hashing, and the login
filter are all exercised together.
"""
import bcrypt
import pytest
from fastapi.testclient import TestClient

from app.models.reference import AppUser
from app.web.deps import get_db
from app.web.main import app

DEV_PASSWORD = "wasatch-dev"


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app, follow_redirects=False) as c:
        yield c
    app.dependency_overrides.clear()


def _login(client, username, password=DEV_PASSWORD):
    return client.post("/login", data={"username": username, "password": password})


def _create_user(client, username, password, role="ap_specialist"):
    return client.post("/admin/users", data={
        "username": username, "full_name": "New Person", "role": role,
        "department_id": "", "authority_limit": "", "password": password})


# --- access control --------------------------------------------------------

def test_cfo_can_reach_user_admin(client):
    _login(client, "glindberg")
    r = client.get("/admin/users")
    assert r.status_code == 200
    assert "Users" in r.text


def test_non_cfo_is_bounced_from_user_admin(client):
    _login(client, "lortiz")
    r = client.get("/admin/users")
    assert r.status_code == 303
    assert r.headers["location"] == "/login"


def test_non_cfo_cannot_create_a_user(client, db_session):
    _login(client, "lortiz")
    before = db_session.query(AppUser).count()
    r = client.post("/admin/users", data={
        "username": "sneaky", "full_name": "X", "role": "ap_specialist",
        "department_id": "", "authority_limit": "", "password": "pw123456"})
    assert r.status_code == 303
    assert r.headers["location"] == "/login"
    assert db_session.query(AppUser).count() == before  # nothing created


# --- creating users --------------------------------------------------------

def test_add_user_stores_a_hashed_password(client, db_session):
    _login(client, "glindberg")
    _create_user(client, "newclerk", "secret-pw")
    u = db_session.query(AppUser).filter_by(username="newclerk").one()
    assert u.password_hash != "secret-pw"                         # not plain text
    assert bcrypt.checkpw(b"secret-pw", u.password_hash.encode())  # a real bcrypt hash
    assert u.is_active == 1


def test_new_user_can_sign_in(client):
    _login(client, "glindberg")
    _create_user(client, "loginclerk", "letmein12")
    r = _login(client, "loginclerk", "letmein12")
    assert r.status_code == 303  # success (a bad password would be 401)


def test_duplicate_username_is_rejected(client, db_session):
    _login(client, "glindberg")
    before = db_session.query(AppUser).count()
    _create_user(client, "lortiz", "pw123456")  # already taken
    assert db_session.query(AppUser).count() == before


# --- deactivation ----------------------------------------------------------

def test_deactivate_revokes_sign_in(client, db_session):
    _login(client, "glindberg")
    _create_user(client, "gone", "pw123456")
    u = db_session.query(AppUser).filter_by(username="gone").one()

    client.post(f"/admin/users/{u.id}/toggle")
    db_session.refresh(u)
    assert u.is_active == 0                       # deactivated, but still on record
    assert _login(client, "gone", "pw123456").status_code == 401  # cannot sign in


def test_reactivate_restores_sign_in(client, db_session):
    _login(client, "glindberg")
    _create_user(client, "backagain", "pw123456")
    u = db_session.query(AppUser).filter_by(username="backagain").one()

    client.post(f"/admin/users/{u.id}/toggle")  # off
    client.post(f"/admin/users/{u.id}/toggle")  # on again
    db_session.refresh(u)
    assert u.is_active == 1


def test_cfo_cannot_deactivate_self(client, db_session):
    _login(client, "glindberg")
    cfo = db_session.query(AppUser).filter_by(username="glindberg").one()
    client.post(f"/admin/users/{cfo.id}/toggle")
    db_session.refresh(cfo)
    assert cfo.is_active == 1  # the self-lockout guard held