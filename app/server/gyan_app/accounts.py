"""Creating an account, signing in and out, and deleting it.

Resetting a forgotten password (there is no mail server):

    python -m gyan_app.accounts set-password someone@example.org
"""

import argparse
import getpass
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gyan_app.auth import (
    Visitor, account_token, forget_token, get_visitor, guest_token, hash_password, new_token,
    password_matches, require_account, throttle,
)
from gyan_app.config import Settings, get_settings
from gyan_app.db import get_engine, get_session
from gyan_app.history import unlink
from gyan_app.models import Conversation, Message, User, UserSession

router = APIRouter(prefix="/api")

MIN_PASSWORD = 8
Email = Annotated[str, StringConstraints(
    strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
)]
NewPassword = Annotated[str, StringConstraints(min_length=MIN_PASSWORD, max_length=128)]
Password = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class Register(BaseModel):
    email: Email
    password: NewPassword
    keep_guest_chats: bool | None = None  # must be said if the guest has chats


class Login(BaseModel):
    email: Email
    password: Password
    keep_guest_chats: bool | None = None


class PasswordOnly(BaseModel):
    password: Password


class Me(BaseModel):
    signed_in: bool
    email: str | None
    guest_questions: int  # asked on this device as a guest, and not yet in any account
    speech: bool  # voice is set up: the app shows the microphone and the play button


class SignedIn(BaseModel):
    token: str  # the account token, for the Authorization header
    forget_guest_token: bool  # the guest became part of the account
    me: Me


def guest_question_count(db: Session, guest: User | None) -> int:
    if guest is None:
        return 0
    return db.scalar(
        select(func.count()).select_from(Message).join(Conversation)
        .where(Conversation.user_id == guest.id, Conversation.deleted_at.is_(None))
    )


def find_account(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def describe(db: Session, account: User | None, guest: User | None) -> Me:
    return Me(
        signed_in=account is not None,
        email=account.email if account else None,
        guest_questions=guest_question_count(db, guest),
        speech=bool(get_settings().speech_url),
    )


def require_choice(db: Session, guest: User | None, keep: bool | None) -> None:
    """Guest chats may be someone else's on a shared device: never move them unasked."""
    if keep is None and guest_question_count(db, guest):
        raise HTTPException(422, "Say whether to add the guest chats to the account (keep_guest_chats).")


def check_password(user: User | None, email: str, password: str, request: Request, status: int) -> None:
    key = (email, request.client.host if request.client else "")
    if throttle.blocked(key):
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
    if not password_matches(user.password_hash if user else None, password):
        throttle.add(key)
        raise HTTPException(status, "Wrong email or password.")
    throttle.succeeded(key)


@router.get("/me", response_model=Me)
def me(visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    return describe(db, visitor.account, visitor.guest)


@router.post("/auth/register", response_model=SignedIn, status_code=201)
def register(
    body: Register,
    request: Request,
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    require_choice(db, visitor.guest, body.keep_guest_chats)
    taken = HTTPException(409, "There is already an account with this email.")
    if find_account(db, body.email):
        raise taken
    forget_token(db, account_token(request))
    guest = visitor.guest
    if guest and body.keep_guest_chats:
        # The guest becomes the account, so its chats come with it
        user = guest
        db.execute(delete(UserSession).where(UserSession.user_id == guest.id))
        guest = None
    else:
        user = User()
        db.add(user)
    user.email, user.password_hash, user.role = body.email, hash_password(body.password), "user"
    try:
        db.flush()
    except IntegrityError:  # registered a moment ago
        db.rollback()
        raise taken from None
    token = new_token(db, user, settings)
    db.commit()
    return SignedIn(token=token, forget_guest_token=visitor.guest is not None and guest is None,
                    me=describe(db, user, guest))


@router.post("/auth/login", response_model=SignedIn)
def login(
    body: Login,
    request: Request,
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    user = find_account(db, body.email)
    check_password(user, body.email, body.password, request, 401)
    guest = visitor.guest
    require_choice(db, guest, body.keep_guest_chats)
    forget_token(db, account_token(request))
    moved = bool(guest and body.keep_guest_chats)
    if moved:
        db.execute(update(Conversation).where(Conversation.user_id == guest.id).values(user_id=user.id))
        db.execute(delete(User).where(User.id == guest.id))  # its tokens go with it
        guest = None
    token = new_token(db, user, settings)
    db.commit()
    return SignedIn(token=token, forget_guest_token=moved, me=describe(db, user, guest))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_session)):
    forget_token(db, account_token(request))
    db.commit()


@router.delete("/account", status_code=204)
def delete_account(
    body: PasswordOnly,
    request: Request,
    account: User = Depends(require_account),
    db: Session = Depends(get_session),
):
    check_password(account, account.email, body.password, request, 403)
    unlink(db, account.id)
    db.execute(delete(User).where(User.id == account.id))  # its tokens go with it
    db.commit()


def set_password(db: Session, email: str, password: str) -> None:
    """Change a password and sign the account out everywhere."""
    user = find_account(db, email)
    if user is None:
        raise ValueError(f"No account with email {email}")
    if not MIN_PASSWORD <= len(password) <= 128:
        raise ValueError(f"The password needs {MIN_PASSWORD} to 128 characters")
    user.password_hash = hash_password(password)
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.commit()


def main():
    parser = argparse.ArgumentParser(description="Manage accounts.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("set-password", help="reset a forgotten password").add_argument("email")
    args = parser.parse_args()
    password = getpass.getpass("New password: ")
    if password != getpass.getpass("Again: "):
        parser.error("the passwords differ")
    with Session(get_engine()) as db:
        try:
            set_password(db, args.email, password)
        except ValueError as error:
            parser.error(str(error))
    print("Password changed.")


if __name__ == "__main__":
    main()
