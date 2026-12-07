"""Database-backed user authentication and local admin bootstrap."""

import os
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import User, AuditLog, LoginAttempt
from .security import hash_password, verify_password

VALID_ROLES = {"admin", "purchasing", "warehouse", "viewer"}


def audit_event(db: Session, username: str | None, action: str, details: str = "") -> None:
    db.add(AuditLog(username=(username or "")[:120] or None, action=action[:80], details=details[:1000]))
    db.commit()


def create_user(db: Session, username: str, password: str, role: str = "viewer") -> User:
    username = (username or "").strip().lower()
    role = (role or "").strip().lower()
    if not username or len(username) > 120 or any(ch.isspace() for ch in username):
        raise ValueError("Username must be 1-120 characters and contain no spaces.")
    if role not in VALID_ROLES:
        raise ValueError(f"Role must be one of: {', '.join(sorted(VALID_ROLES))}.")
    if db.query(User).filter(User.username == username).first():
        raise ValueError("That username already exists.")
    user = User(username=username, password_hash=hash_password(password), role=role, is_active=True)
    db.add(user)
    db.commit()
    audit_event(db, username, "user_created", f"role={role}")
    db.refresh(user)
    return user


def ensure_bootstrap_admin() -> bool:
    """Create the first admin only when explicit non-placeholder env credentials exist.

    Returns True when at least one account exists, so existing installations can
    continue to log in without retaining bootstrap credentials in their environment.
    """
    username = os.getenv("SRM_ADMIN_USERNAME", "").strip().lower()
    password = os.getenv("SRM_ADMIN_PASSWORD", "")
    placeholder = password.upper().startswith(("CHANGE-ME", "REPLACE-ME", "SET-A-"))
    with get_db() as db:
        if username and password and not placeholder and len(password) >= 12:
            existing = db.query(User).filter(User.username == username).first()
            if existing is None:
                create_user(db, username, password, "admin")
        return db.query(User).count() > 0


def authenticate_user(username: str, password: str) -> Optional[dict]:
    username = (username or "").strip().lower()[:120]
    if not username or not password:
        return None
    with get_db() as db:
        now = datetime.utcnow()
        cutoff = now - timedelta(minutes=15)
        db.query(LoginAttempt).filter(LoginAttempt.created_at < now - timedelta(days=1)).delete(synchronize_session=False)
        failed_count = db.query(LoginAttempt).filter(
            LoginAttempt.username == username,
            LoginAttempt.succeeded.is_(False),
            LoginAttempt.created_at >= cutoff,
        ).count()
        if failed_count >= 5:
            audit_event(db, username, "login_throttled", "five or more failed attempts in 15 minutes")
            return None
        user = db.query(User).filter(User.username == username).first()
        valid = bool(user and user.is_active and verify_password(password, user.password_hash))
        db.add(LoginAttempt(username=username, succeeded=valid))
        db.commit()
        if not valid:
            audit_event(db, username, "login_failed", "unknown, inactive account or invalid password")
            return None
        audit_event(db, username, "login_succeeded")
        return {
            "id": user.id,
            "username": user.username,
            "role": user.role,
            "updated_at": user.updated_at.isoformat() if user.updated_at else "",
        }


def set_user_password(db: Session, username: str, password: str) -> None:
    user = db.query(User).filter(User.username == username.strip().lower()).first()
    if user is None:
        raise ValueError("User not found.")
    user.password_hash = hash_password(password)
    db.commit()
    audit_event(db, user.username, "password_changed")


def set_user_active(db: Session, username: str, active: bool) -> None:
    user = db.query(User).filter(User.username == username.strip().lower()).first()
    if user is None:
        raise ValueError("User not found.")
    if not active and user.role == "admin":
        other_admins = db.query(User).filter(User.role == "admin", User.is_active.is_(True), User.id != user.id).count()
        if other_admins == 0:
            raise ValueError("Cannot disable the last active administrator.")
    user.is_active = bool(active)
    db.commit()
    audit_event(db, user.username, "user_enabled" if active else "user_disabled")
