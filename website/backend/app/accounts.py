"""Creating an account, signing in and out, and deleting it.

Resetting a forgotten password (there is no mail server), and saying who may use the admin page:

    python -m app.accounts set-password someone@example.org
    python -m app.accounts make-admin someone@example.org
    python -m app.accounts remove-admin someone@example.org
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
    admin: bool = False
    speech: bool  # voice is set up


def guest_question_count(db: Session, guest: User | None) -> int:
    if guest is None:
        return 0
    return db.scalar(
        select(func.count()).select_from(Message).join(Conversation)
        .where(Conversation.user_id == guest.id, Conversation.deleted_at.is_(None))
    )


def find_account(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.email) == email.lower()))


def describe(db: Session, account: User | None, guest: User | None, settings: Settings) -> Me:
    """Who this browser is, and what the site offers."""
    return Me(
        signed_in=account is not None,
        email=account.email if account else None,
        guest_questions=guest_question_count(db, guest),
        admin=account is not None and account.role == "admin",
        speech=bool(settings.speech_url),
    )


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
def me(
    visitor: Visitor = Depends(get_visitor),
    db: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    return describe(db, visitor.account, visitor.guest, settings)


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
    start_session(db, user, request, response, ACCOUNT_COOKIE, settings)
    db.commit()
    return describe(db, user, guest, settings)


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
    start_session(db, user, request, response, ACCOUNT_COOKIE, settings)
    db.commit()
    return describe(db, user, guest, settings)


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


def set_admin(db: Session, email: str, admin: bool) -> None:
    user = find_account(db, email)
    if user is None:
        raise ValueError(f"No account with email {email}. Create it on the site first.")
    user.role = "admin" if admin else "user"
    db.commit()


def main():
    parser = argparse.ArgumentParser(description="Manage accounts.")
    commands = parser.add_subparsers(dest="command", required=True)
    for command, help_text in (
        ("set-password", "reset a forgotten password"),
        ("make-admin", "let an account use the admin page"),
        ("remove-admin", "make an admin an ordinary account again"),
    ):
        commands.add_parser(command, help=help_text).add_argument("email")
    args = parser.parse_args()

    if args.command == "set-password":
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Again: "):
            parser.error("the passwords differ")
    with Session(get_engine()) as db:
        try:
            if args.command == "set-password":
                set_password(db, args.email, password)
            else:
                set_admin(db, args.email, args.command == "make-admin")
        except ValueError as error:
            parser.error(str(error))
    print({"set-password": "Password changed.", "make-admin": "Now an admin.", "remove-admin": "No longer an admin."}[args.command])


if __name__ == "__main__":
    main()
