"""Passwords, and the tokens that say who is using the app.

The app keeps two tokens: its guest's, made at the first question, and an account's while signed in.
It sends them as `X-Guest-Token` and `Authorization: Bearer ...`. Signing out drops the account token
only, so chats that were not moved to the account show again.
"""

import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError
from fastapi import Depends, HTTPException, Request
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from gyan_app.config import Settings, get_settings
from gyan_app.db import get_session
from gyan_app.models import User, UserSession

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


def new_token(db: Session, user: User, settings: Settings) -> str:
    """A new token for this user. The caller commits."""
    token = secrets.token_urlsafe(32)
    expires = datetime.now(timezone.utc) + timedelta(days=settings.session_days)
    db.add(UserSession(user_id=user.id, token_hash=_token_hash(token), expires_at=expires))
    return token


def forget_token(db: Session, token: str | None) -> None:
    """The caller commits."""
    if token:
        db.execute(delete(UserSession).where(UserSession.token_hash == _token_hash(token)))


def account_token(request: Request) -> str | None:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    return token.strip() or None if scheme.lower() == "bearer" else None


def guest_token(request: Request) -> str | None:
    return request.headers.get("x-guest-token", "").strip() or None


def _read(db: Session, token: str | None, guest: bool, settings: Settings) -> User | None:
    if not token:
        return None
    row = db.execute(
        select(UserSession, User).join(User).where(UserSession.token_hash == _token_hash(token))
    ).first()
    now = datetime.now(timezone.utc)
    if row is None or row[0].expires_at <= now or (row[1].role == "guest") != guest:
        return None
    session, user = row
    lifetime = timedelta(days=settings.session_days)
    if session.expires_at - now < lifetime - timedelta(days=1):  # extend at most once a day
        session.expires_at = now + lifetime
        db.commit()
    return user


@dataclass
class Visitor:
    account: User | None  # signed in
    guest: User | None  # this device's guest, if it has asked anything

    @property
    def user(self) -> User | None:
        """Whose chats these are."""
        return self.account or self.guest


def get_visitor(
    request: Request, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)
) -> Visitor:
    return Visitor(
        account=_read(db, account_token(request), False, settings),
        guest=_read(db, guest_token(request), True, settings),
    )


def address(request: Request) -> tuple:
    return (request.client.host if request.client else "",)


class Throttle:
    """Counts recent events by key, such as wrong passwords, in memory: enough for one server process."""

    def __init__(self, limit: int = 5, seconds: int = 15 * 60):
        self.limit, self.seconds = limit, seconds
        self._events: dict[tuple, list[float]] = {}

    def _recent(self, key: tuple) -> list[float]:
        since = time.monotonic() - self.seconds
        recent = [t for t in self._events.get(key, []) if t > since]
        if recent:
            self._events[key] = recent
        else:
            self._events.pop(key, None)
        return recent

    def blocked(self, key: tuple) -> bool:
        return len(self._recent(key)) >= self.limit

    def add(self, key: tuple) -> None:
        self._events[key] = [*self._recent(key), time.monotonic()]

    def succeeded(self, key: tuple) -> None:
        self._events.pop(key, None)

    def clear(self) -> None:
        self._events.clear()


throttle = Throttle()


def require_account(visitor: Visitor = Depends(get_visitor)) -> User:
    if visitor.account is None:
        raise HTTPException(401, "Sign in first.")
    return visitor.account
