"""Passwords, and the cookies that say who is visiting.

A browser can hold two sessions: its guest's, made at the first question, and an account's while
signed in. Signing out leaves the guest's, so chats that were not moved to the account show again.
"""

import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_session
from app.models import User, UserSession

ACCOUNT_COOKIE = "gs_account"
GUEST_COOKIE = "gs_guest"

hasher = PasswordHasher()
# Checked when there is no such account, so that an unknown email takes as long as a wrong password
NO_ACCOUNT_HASH = hasher.hash(secrets.token_urlsafe())


def hash_password(password: str) -> str:
    return hasher.hash(password)


def password_matches(password_hash: str | None, password: str) -> bool:
    try:
        hasher.verify(password_hash or NO_ACCOUNT_HASH, password)
    except (Argon2Error, InvalidHashError):
        return False
    return password_hash is not None


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _set_cookie(request: Request, response: Response, name: str, token: str, settings: Settings) -> None:
    # Over HTTPS the cookie is never sent without it. Behind the proxy, the scheme is the visitor's.
    secure = settings.cookie_secure or request.url.scheme == "https"
    response.set_cookie(
        name, token, max_age=settings.session_days * 86400,
        httponly=True, samesite="lax", secure=secure,
    )


def start_session(
    db: Session, user: User, request: Request, response: Response, cookie: str, settings: Settings
) -> None:
    """A new token for this browser. The caller commits."""
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=settings.session_days)
    db.add(UserSession(user_id=user.id, token_hash=_token_hash(token), expires_at=expires))
    _set_cookie(request, response, cookie, token, settings)


def end_session(db: Session, request: Request, response: Response, cookie: str) -> None:
    """Forget this browser's session. The caller commits."""
    if token := request.cookies.get(cookie):
        db.execute(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))
        response.delete_cookie(cookie)


def _read_session(db: Session, request: Request, response: Response, cookie: str, settings: Settings) -> User | None:
    token = request.cookies.get(cookie)
    if not token:
        return None
    row = db.execute(
        select(UserSession, User).join(User).where(UserSession.token_hash == _token_hash(token))
    ).first()
    now = datetime.now(timezone.utc)
    if row is None or row[0].expires_at <= now or (row[1].role == "guest") != (cookie == GUEST_COOKIE):
        end_session(db, request, response, cookie)
        db.commit()
        return None
    visit, user = row
    lifetime = timedelta(days=settings.session_days)
    if visit.expires_at - now < lifetime - timedelta(days=1):  # extend at most once a day
        visit.expires_at = now + lifetime
        db.commit()
        _set_cookie(request, response, cookie, token, settings)
    return user


@dataclass
class Visitor:
    account: User | None  # signed in
    guest: User | None  # this browser's guest, if it has asked anything

    @property
    def user(self) -> User | None:
        """Whose chats these are."""
        return self.account or self.guest


def get_visitor(
    request: Request,
    response: Response,
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Visitor:
    return Visitor(
        account=_read_session(db, request, response, ACCOUNT_COOKIE, settings),
        guest=_read_session(db, request, response, GUEST_COOKIE, settings),
    )


def require_admin(visitor: Visitor = Depends(get_visitor)) -> User:
    if visitor.account is None:
        raise HTTPException(401, "Sign in first.")
    if visitor.account.role != "admin":
        raise HTTPException(403, "This account is not an admin.")
    return visitor.account


class Throttle:
    """Counts recent events by key, such as wrong passwords, in memory: enough for one server process."""

    def __init__(self, limit: int = 5, seconds: int = 15 * 60):
        self.limit, self.seconds = limit, seconds
        self._failures: dict[tuple, list[float]] = {}

    def _recent(self, key: tuple) -> list[float]:
        since = time.monotonic() - self.seconds
        recent = [t for t in self._failures.get(key, []) if t > since]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def blocked(self, key: tuple) -> bool:
        return len(self._recent(key)) >= self.limit

    def add(self, key: tuple) -> None:
        """Count one more."""
        self._failures[key] = [*self._recent(key), time.monotonic()]

    failed = add

    def succeeded(self, key: tuple) -> None:
        self._failures.pop(key, None)

    def clear(self) -> None:
        self._failures.clear()


throttle = Throttle()
