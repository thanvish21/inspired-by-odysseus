"""Login / logout / password change."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from nostos.core import auth
from nostos.core.database import User, get_db
from nostos.routes.deps import current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    username: str
    password: str


class PasswordChangeIn(BaseModel):
    new_password: str


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    token = auth.login(db, body.username, body.password)
    if token is None:
        raise HTTPException(401, "invalid credentials")
    user = auth.resolve_token(db, token)
    return {
        "token": token,
        "username": user.username if user else body.username,
        "must_change_password": user.must_change_password if user else False,
    }


@router.post("/logout")
def logout(
    x_auth_token: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if x_auth_token:
        auth.logout(db, x_auth_token)
    return {"ok": True}


@router.post("/password")
def change_password(
    body: PasswordChangeIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if len(body.new_password) < 8:
        raise HTTPException(400, "password must be at least 8 characters")
    user.password_hash = auth.hash_password(body.new_password)
    user.must_change_password = False
    db.commit()
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username, "is_admin": user.is_admin}
