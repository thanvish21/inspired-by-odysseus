"""Shared FastAPI dependencies (auth guard)."""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from nostos.config import get_settings
from nostos.core import auth
from nostos.core.database import User, get_db


def current_user(
    authorization: str | None = Header(default=None),
    x_auth_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    settings = get_settings()
    if not settings.auth_enabled:
        # Auth disabled: act as the first user (single-tenant local mode).
        user = db.query(User).first()
        if user is None:
            raise HTTPException(503, "no users provisioned")
        return user

    token = x_auth_token
    if not token and authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:]
    if not token:
        raise HTTPException(401, "missing auth token")

    user = auth.resolve_token(db, token)
    if user is None:
        raise HTTPException(401, "invalid or expired token")
    return user
