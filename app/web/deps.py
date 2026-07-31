"""Shared web dependencies: a request-scoped database session and the user gate.

get_db yields a session closed at the end of the request. current_user reads the
signed session cookie and loads the user, or None. require_user is the gate for
pages that need a login — it raises NotAuthenticated, which main.py turns into a
redirect to the sign-in page rather than a bare 401.
"""
from __future__ import annotations

from fastapi import Depends, Request

from app.database import SessionLocal
from app.models.reference import AppUser


class NotAuthenticated(Exception):
    """Raised when a protected page is reached without a signed-in user."""


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def current_user(request: Request, db=Depends(get_db)) -> AppUser | None:
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.get(AppUser, user_id)


def require_user(user=Depends(current_user)) -> AppUser:
    if user is None:
        raise NotAuthenticated()
    return user
    