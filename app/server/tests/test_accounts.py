"""Guests, accounts, their chats, and deleting them."""

from datetime import datetime, timedelta, timezone

import pytest
from conftest import Device
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from gyan_app.accounts import set_password
from gyan_app.db import get_engine
from gyan_app.main import app
from gyan_app.models import Conversation, Message, User, UserSession

QUESTION = "How to do Shavasana?"
EMAIL, PASSWORD = "asha@example.org", "correct horse"


@pytest.fixture
def other(client):
    """A second browser."""
    return Device()


def ask(browser, question=QUESTION, language="en", **more):
    response = browser.post("/api/chat", json={"question": question, "language": language, **more})
    assert response.status_code == 200, response.text
    return response.json()


def register(browser, email=EMAIL, password=PASSWORD, keep=None, status=201):
    response = browser.post("/api/auth/register", json={"email": email, "password": password, "keep_guest_chats": keep})
    assert response.status_code == status, response.text
    return response


def login(browser, email=EMAIL, password=PASSWORD, keep=None, status=200):
    response = browser.post("/api/auth/login", json={"email": email, "password": password, "keep_guest_chats": keep})
    assert response.status_code == status, response.text
    return response


def me(browser):
    return browser.get("/api/me").json()


def titles(browser):
    return [chat["title"] for chat in browser.get("/api/conversations").json()]


def count(model, *where):
    with Session(get_engine()) as session:
        return session.scalar(select(func.count()).select_from(model).where(*where))


def test_looking_creates_nobody(client):
    assert me(client) == {"signed_in": False, "email": None, "guest_questions": 0, "speech": False}
    assert titles(client) == []
    assert count(User) == 0 and client.guest_token is None


def test_a_guest_is_remembered_from_the_first_question(client):
    response = client.post("/api/chat", json={"question": QUESTION, "language": "en"})

    token = response.json()["guest_token"]
    assert token and "set-cookie" not in response.headers
    assert response.headers["cache-control"] == "no-store"
    first = response.json()["conversation_id"]
    again = ask(client, conversation_id=first)
    assert again["conversation_id"] == first and again["guest_token"] is None  # given once
    ask(client, "What is Yoga?")
    assert count(User) == 1 and titles(client) == ["What is Yoga?", QUESTION]
    assert me(client)["guest_questions"] == 3
    with Session(get_engine()) as session:  # only a hash of the token is kept
        assert session.scalar(select(UserSession.token_hash)) != token


def test_register_stores_a_hash_and_signs_in(client):
    register(client, email="  Asha@Example.ORG ")

    assert me(client) == {"signed_in": True, "email": EMAIL, "guest_questions": 0, "speech": False}
    with Session(get_engine()) as session:
        user = session.scalar(select(User))
        assert user.role == "user" and user.password_hash.startswith("$argon2") and PASSWORD not in user.password_hash


@pytest.mark.parametrize("email, password", [("not-an-email", PASSWORD), (EMAIL, "short"), (EMAIL, "x" * 129)])
def test_register_refuses_bad_values(client, email, password):
    register(client, email, password, status=422)
    assert count(User) == 0


def test_an_email_has_one_account(client, other):
    register(client)
    register(other, EMAIL.upper(), status=409)
    assert not me(other)["signed_in"]


def test_register_asks_before_moving_guest_chats(client):
    ask(client)

    register(client, status=422)

    assert not me(client)["signed_in"] and count(User, User.role == "user") == 0


def test_register_keeping_the_guest_chats(client):
    conversation = ask(client)["conversation_id"]

    register(client, keep=True)

    assert titles(client) == [QUESTION] and me(client)["guest_questions"] == 0
    assert count(User) == 1 and client.guest_token is None
    assert ask(client, conversation_id=conversation)["conversation_id"] == conversation
    client.post("/api/auth/logout")
    assert titles(client) == []


def test_register_leaving_the_guest_chats(client):
    conversation = ask(client)["conversation_id"]

    register(client, keep=False)

    assert titles(client) == [] and me(client)["guest_questions"] == 1
    assert client.get(f"/api/conversations/{conversation}").status_code == 404
    client.post("/api/auth/logout")
    assert titles(client) == [QUESTION]  # still the guest's


def test_sign_in_moves_the_guest_chats_when_asked(client, other):
    register(client)
    ask(other)
    login(other, status=422)  # not said
    assert not me(other)["signed_in"]

    login(other, keep=True)

    assert titles(other) == [QUESTION] == titles(client)
    assert count(User) == 1 and other.guest_token is None


def test_sign_in_leaves_the_guest_chats_when_asked(client, other):
    register(client)
    ask(other, "What is Yoga?")

    login(other, keep=False)
    assert titles(other) == [] == titles(client)
    ask(other)  # asked while signed in: the account's

    other.post("/api/auth/logout")
    assert titles(other) == ["What is Yoga?"] and titles(client) == [QUESTION]


def test_history_follows_the_account(client, other):
    register(client)
    conversation = ask(client)["conversation_id"]
    ask(client, "पतंजलि योग सूत्र का पहला सूत्र क्या है?", "hi", conversation_id=conversation)
    login(other)

    [chat] = other.get("/api/conversations").json()
    opened = other.get(f"/api/conversations/{chat['id']}").json()

    assert (chat["title"], chat["language"], chat["questions"]) == (QUESTION, "en", 2)
    assert [m["language"] for m in opened["messages"]] == ["en", "hi"]
    first, second = (m["reply"] for m in opened["messages"])
    assert first["reference"]["book"] == "Haṭha Yoga Pradīpikā" and first["sanskrit"]
    assert second["reference"]["book"] == "पतंजलि योग सूत्र" and second["suggestion"]


def test_opened_history_matches_what_was_first_shown(client):
    shown = ask(client)

    [exchange] = client.get(f"/api/conversations/{shown['conversation_id']}").json()["messages"]

    assert exchange["reply"] == {k: v for k, v in shown.items() if k != "guest_token"}


@pytest.mark.parametrize("signed_in", [True, False])
def test_nobody_else_can_read_continue_or_delete_a_chat(client, other, signed_in):
    conversation = ask(client)["conversation_id"]
    if signed_in:
        register(client, keep=True)
    register(other, "other@example.org")

    assert titles(other) == []
    assert other.get(f"/api/conversations/{conversation}").status_code == 404
    assert other.delete(f"/api/conversations/{conversation}").status_code == 404
    other.delete("/api/conversations")
    body = {"question": QUESTION, "language": "en", "conversation_id": conversation}
    assert other.post("/api/chat", json=body).status_code == 404
    assert Device().post("/api/chat", json=body).status_code == 404  # a browser nobody knows
    assert titles(client) == [QUESTION]


def test_deleting_keeps_the_messages_and_removes_the_link(client):
    register(client)
    first = ask(client)["conversation_id"]
    ask(client, "What is Yoga?")

    assert client.delete(f"/api/conversations/{first}").status_code == 204

    assert titles(client) == ["What is Yoga?"]
    assert client.get(f"/api/conversations/{first}").status_code == 404
    assert count(Message) == 2
    assert count(Conversation, Conversation.user_id.is_(None), Conversation.deleted_at.is_not(None)) == 1

    assert client.delete("/api/conversations").status_code == 204
    assert titles(client) == [] and count(Message) == 2
    assert count(Conversation, Conversation.user_id.is_not(None)) == 0


def test_a_guest_can_delete(client):
    ask(client)

    client.delete("/api/conversations")

    assert titles(client) == [] and me(client)["guest_questions"] == 0 and count(Message) == 1


def test_delete_account_needs_the_password(client, other):
    register(client)
    ask(client)
    assert other.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code == 401
    assert client.request("DELETE", "/api/account", json={"password": "wrong"}).status_code == 403
    assert me(client)["signed_in"]

    assert client.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code == 204

    assert not me(client)["signed_in"] and count(User) == 0 and count(UserSession) == 0
    assert count(Message) == 1 and count(Conversation, Conversation.deleted_at.is_not(None)) == 1
    login(client, status=401)
    register(client)  # the email is free again


def test_wrong_passwords_are_limited(client):
    register(client)
    client.post("/api/auth/logout")
    assert login(client, password="wrong", status=401).json() == login(
        client, "nobody@example.org", status=401
    ).json()  # does not say which emails exist
    for _ in range(4):
        login(client, password="wrong", status=401)

    login(client, status=429)  # even the right one, for a while


def test_signing_out_ends_only_that_browser(client, other):
    register(client)
    login(other)
    token = client.account_token

    assert client.post("/api/auth/logout").status_code == 204

    assert not me(client)["signed_in"] and me(other)["signed_in"]
    client.account_token = token  # an old copy of the token is useless
    assert not me(client)["signed_in"]


def test_each_sign_in_gets_a_new_token(client):
    register(client)
    first = client.account_token

    login(client)

    assert client.account_token != first and count(UserSession) == 1


def test_sessions_expire_and_are_extended_by_visits(client):
    register(client)

    def set_expiry(delta):
        with Session(get_engine()) as session:
            session.scalar(select(UserSession)).expires_at = datetime.now(timezone.utc) + delta
            session.commit()

    set_expiry(timedelta(days=2))
    assert me(client)["signed_in"]
    with Session(get_engine()) as session:
        assert session.scalar(select(UserSession.expires_at)) > datetime.now(timezone.utc) + timedelta(days=29)

    set_expiry(timedelta(seconds=-1))
    assert not me(client)["signed_in"]


def test_tokens_cannot_swap_roles(client):
    ask(client)
    register(client, keep=False)
    guest, account = client.guest_token, client.account_token

    client.account_token, client.guest_token = guest, account

    assert not me(client)["signed_in"] and me(client)["guest_questions"] == 0


def test_only_the_app_may_call_from_a_web_view(client):
    preflight = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "authorization,content-type"}
    for origin in ("tauri://localhost", "http://tauri.localhost", "https://tauri.localhost"):
        response = client.options("/api/chat", headers={"Origin": origin, **preflight})
        assert response.status_code == 200 and response.headers["access-control-allow-origin"] == origin
    response = client.options("/api/chat", headers={"Origin": "https://evil.example", **preflight})
    assert "access-control-allow-origin" not in response.headers
    reply = client.post("/api/chat", json={"question": QUESTION, "language": "en"}, headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in reply.headers  # the page there cannot read the answer or token


def test_a_bad_authorization_header_is_ignored(client):
    for header in ("Basic abc", "Bearer", "Bearer  ", "nonsense"):
        assert not client.get("/api/me", headers={"Authorization": header}).json()["signed_in"]


def test_password_reset_signs_the_account_out(client):
    register(client)

    with Session(get_engine()) as session:
        set_password(session, EMAIL.upper(), "another password")
        with pytest.raises(ValueError):
            set_password(session, "nobody@example.org", "another password")
        with pytest.raises(ValueError):
            set_password(session, EMAIL, "short")

    assert not me(client)["signed_in"]
    login(client, status=401)
    login(client, password="another password")
