"""Authentication: bcrypt password hashing + opaque bearer tokens.

On first boot, if no users exist, an admin ("captain" by default) is created.
The password comes from NOSTOS_ADMIN_PASSWORD, or a random one is generated and
printed to the log exactly once — the user must change it on first login.
"""

from __future__ import annotations

import logging
import secrets
from datetime import UTC, datetime, timedelta

import bcrypt
from sqlalchemy import select
from sqlalchemy.orm import Session

from nostos.config import get_settings
from nostos.core.database import AuthSession, User

logger = logging.getLogger("nostos.auth")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def bootstrap_admin(db: Session) -> None:
    """Create the initial admin account if the user table is empty."""
    settings = get_settings()
    existing = db.scalar(select(User).limit(1))
    if existing is not None:
        return

    password = settings.admin_password or secrets.token_urlsafe(12)
    must_change = settings.admin_password is None
    admin = User(
        username=settings.admin_user,
        password_hash=hash_password(password),
        is_admin=True,
        must_change_password=must_change,
    )
    db.add(admin)
    db.commit()

    if must_change:
        logger.warning(
            "First boot: created admin '%s' with temporary password: %s "
            "(change it after first login)",
            settings.admin_user,
            password,
        )
    else:
        logger.info("Created admin '%s' from NOSTOS_ADMIN_PASSWORD.", settings.admin_user)


def login(db: Session, username: str, password: str) -> str | None:
    """Validate credentials and return a fresh bearer token, or None."""
    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        return None
    return issue_token(db, user)


def issue_token(db: Session, user: User) -> str:
    settings = get_settings()
    token = secrets.token_urlsafe(32)
    expires = datetime.now(UTC) + timedelta(hours=settings.session_ttl_hours)
    db.add(AuthSession(token=token, user_id=user.id, expires_at=expires))
    db.commit()
    return token


def resolve_token(db: Session, token: str) -> User | None:
    """Return the user for a valid, unexpired token."""
    session = db.scalar(select(AuthSession).where(AuthSession.token == token))
    if session is None:
        return None
    expires = session.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires < datetime.now(UTC):
        db.delete(session)
        db.commit()
        return None
    return db.get(User, session.user_id)


def logout(db: Session, token: str) -> None:
    session = db.scalar(select(AuthSession).where(AuthSession.token == token))
    if session is not None:
        db.delete(session)
        db.commit()
