import hashlib
import secrets
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import LoginAttempt, LoginSession, User, now

COOKIE = "fi_session"
_ph = PasswordHasher()
_DUMMY = _ph.hash("timing-equaliser")
MAX_ATTEMPTS, WINDOW = 8, timedelta(minutes=15)


def hash_password(p: str) -> str:
    return _ph.hash(p)


def verify_password(p: str, hashed: str | None) -> bool:
    try:
        return _ph.verify(hashed or _DUMMY, p) and hashed is not None
    except (VerifyMismatchError, InvalidHashError):
        return False


def _digest(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def check_throttle(db: Session, email: str) -> str:
    key = _digest(email.lower())
    db.execute(delete(LoginAttempt).where(LoginAttempt.at < now() - WINDOW))
    n = db.scalar(select(func.count()).select_from(LoginAttempt).where(LoginAttempt.key == key))
    if n and n >= MAX_ATTEMPTS:
        raise HTTPException(429, "Too many attempts. Wait 15 minutes and try again.")
    return key


def open_session(db: Session, user: User, user_agent: str) -> str:
    token = secrets.token_urlsafe(32)
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now()))
    db.add(LoginSession(token_hash=_digest(token), user_id=user.id, user_agent=user_agent[:300],
                        expires_at=now() + timedelta(days=get_settings().session_days)))
    return token


def close_session(db: Session, token: str) -> None:
    db.execute(delete(LoginSession).where(LoginSession.token_hash == _digest(token)))


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    if token:
        s = db.get(LoginSession, _digest(token))
        if s and s.expires_at > now():
            user = db.get(User, s.user_id)
            if user:
                return user
    raise HTTPException(401, "Sign in to continue.")
