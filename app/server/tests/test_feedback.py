"""Thumbs up and down on answers."""

import pytest
from conftest import Device
from sqlalchemy import select
from sqlalchemy.orm import Session

from gyan_app.db import get_engine
from gyan_app.main import app
from gyan_app.models import Feedback

QUESTION = "How to do Shavasana?"


@pytest.fixture
def other(client):
    """A second browser."""
    return Device()


def ask(browser, question=QUESTION):
    response = browser.post("/api/chat", json={"question": question, "language": "en"})
    assert response.status_code == 200, response.text
    return response.json()


def path(reply):
    return f"/api/messages/{reply['message_id']}/feedback"


def votes():
    with Session(get_engine()) as session:
        return [(v.message_id, v.rating, v.comment) for v in session.scalars(select(Feedback).order_by(Feedback.id))]


def test_rate_change_and_remove(client):
    reply = ask(client)
    message = reply["message_id"]

    response = client.put(path(reply), json={"rating": 1})
    assert response.json() == {"rating": 1, "comment": None}
    assert votes() == [(message, 1, None)]

    client.put(path(reply), json={"rating": -1, "comment": "  wrong pose \n"})
    assert votes() == [(message, -1, "wrong pose")]  # still one row

    client.put(path(reply), json={"rating": 1, "comment": "   "})
    assert votes() == [(message, 1, None)]

    assert client.delete(path(reply)).status_code == 204
    assert votes() == []
    assert client.delete(path(reply)).status_code == 204  # removing nothing is fine


def test_nothing_found_can_be_rated(client):
    reply = ask(client, "What is the capital of France?")
    assert not reply["answered"]

    assert client.put(path(reply), json={"rating": -1, "comment": "expected an answer"}).status_code == 200


@pytest.mark.parametrize("body", [{}, {"rating": 0}, {"rating": 2}, {"rating": 1, "comment": "x" * 1001}])
def test_bad_ratings_are_refused(client, body):
    assert client.put(path(ask(client)), json=body).status_code == 422
    assert votes() == []


def test_only_the_asker_can_rate(client, other):
    reply = ask(client)
    client.put(path(reply), json={"rating": 1})

    assert other.put(path(reply), json={"rating": -1}).status_code == 404  # not known at all
    ask(other)
    assert other.put(path(reply), json={"rating": -1}).status_code == 404  # another guest
    assert other.delete(path(reply)).status_code == 404
    assert client.put("/api/messages/999999/feedback", json={"rating": 1}).status_code == 404
    assert votes() == [(reply["message_id"], 1, None)]


def test_another_device_cannot_rate_with_no_token(client):
    reply = ask(client)
    response = Device().put(path(reply), json={"rating": 1})  # what another website could do

    assert response.status_code == 404


def test_an_account_keeps_its_guest_votes(client):
    reply = ask(client)
    client.put(path(reply), json={"rating": 1})
    details = {"email": "asha@example.org", "password": "correct horse", "keep_guest_chats": True}
    assert client.post("/api/auth/register", json=details).status_code == 201

    assert client.put(path(reply), json={"rating": -1}).status_code == 200


def test_history_shows_the_vote(client):
    first = ask(client)
    client.put(path(first), json={"rating": -1, "comment": "wrong pose"})
    chat = f"/api/conversations/{first['conversation_id']}"

    assert client.get(chat).json()["messages"][0]["feedback"] == {"rating": -1, "comment": "wrong pose"}

    client.delete(path(first))
    assert client.get(chat).json()["messages"][0]["feedback"] is None


def test_deleting_the_chat_keeps_the_vote(client):
    reply = ask(client)
    client.put(path(reply), json={"rating": -1, "comment": "wrong pose"})

    assert client.delete("/api/conversations").status_code == 204

    assert votes() == [(reply["message_id"], -1, "wrong pose")]
    assert client.put(path(reply), json={"rating": 1}).status_code == 404  # no longer theirs
