"""Creating an account, signing in and out, and deleting it.

Resetting a forgotten password (there is no mail server):

    python -m app.accounts set-password someone@example.org
"""

import argparse
import getpass
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, StringConstraints
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import (
    ACCOUNT_COOKIE, GUEST_COOKIE, Visitor, end_session, get_visitor, hash_password,
    password_matches, start_session, throttle,
)
from app.config import Settings, get_settings
from app.db import get_engine, get_session
from app.history import unlink
from app.models import Conversation, Message, User, UserSession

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
    guest_questions: int  # asked in this browser as a guest, and not yet in any account


def guest_question_count(db: Session, guest: User | None) -> int:
    if guest is None:
        return 0
    return db.scalar(
        select(func.count()).select_from(Message).join(Conversation)
        .where(Conversation.user_id == guest.id, Conversation.deleted_at.is_(None))
    )


def find_account(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def require_choice(db: Session, guest: User | None, keep: bool | None) -> None:
    """Guest chats may be someone else's on a shared computer: never move them unasked."""
    if keep is None and guest_question_count(db, guest):
        raise HTTPException(422, "Say whether to add the guest chats to the account (keep_guest_chats).")


def _key(email: str, request: Request) -> tuple:
    return email, request.client.host if request.client else ""


def check_password(user: User | None, email: str, password: str, request: Request, status: int) -> None:
    key = _key(email, request)
    if throttle.blocked(key):
        raise HTTPException(429, "Too many wrong passwords. Try again in 15 minutes.")
    if not password_matches(user.password_hash if user else None, password):
        throttle.failed(key)
        raise HTTPException(status, "Wrong email or password.")
    throttle.succeeded(key)


@router.get("/me", response_model=Me)
def me(visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    account = visitor.account
    return Me(
        signed_in=account is not None,
        email=account.email if account else None,
        guest_questions=guest_question_count(db, visitor.guest),
    )


@router.post("/auth/register", response_model=Me, status_code=201)
def register(
    body: Register,
    request: Request,
    response: Response,
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    require_choice(db, visitor.guest, body.keep_guest_chats)
    taken = HTTPException(409, "There is already an account with this email.")
    if find_account(db, body.email):
        raise taken
    end_session(db, request, response, ACCOUNT_COOKIE)

    guest = visitor.guest
    if guest and body.keep_guest_chats:
        # The guest becomes the account, so its chats come with it
        user = guest
        db.execute(delete(UserSession).where(UserSession.user_id == guest.id))
        response.delete_cookie(GUEST_COOKIE)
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
    start_session(db, user, response, ACCOUNT_COOKIE, settings)
    db.commit()
    return Me(signed_in=True, email=user.email, guest_questions=guest_question_count(db, guest))


@router.post("/auth/login", response_model=Me)
def login(
    body: Login,
    request: Request,
    response: Response,
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    user = find_account(db, body.email)
    check_password(user, body.email, body.password, request, 401)
    guest = visitor.guest
    require_choice(db, guest, body.keep_guest_chats)
    end_session(db, request, response, ACCOUNT_COOKIE)
    if guest and body.keep_guest_chats:
        db.execute(update(Conversation).where(Conversation.user_id == guest.id).values(user_id=user.id))
        db.execute(delete(User).where(User.id == guest.id))  # its sessions go with it
        response.delete_cookie(GUEST_COOKIE)
        guest = None
    start_session(db, user, response, ACCOUNT_COOKIE, settings)
    db.commit()
    return Me(signed_in=True, email=user.email, guest_questions=guest_question_count(db, guest))


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_session)):
    end_session(db, request, response, ACCOUNT_COOKIE)
    db.commit()


@router.delete("/account", status_code=204)
def delete_account(
    body: PasswordOnly,
    request: Request,
    response: Response,
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
):
    account = visitor.account
    if account is None:
        raise HTTPException(401, "Sign in first.")
    check_password(account, account.email, body.password, request, 403)
    unlink(db, account.id)
    end_session(db, request, response, ACCOUNT_COOKIE)
    db.execute(delete(User).where(User.id == account.id))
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
