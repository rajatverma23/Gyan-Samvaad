"""The admin page: who may use it, what needs attention, editing entries, and exports."""

import csv
import io
import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import importer
from app.accounts import set_admin
from app.db import get_engine
from app.main import app
from app.models import Embedding, Entry, Message

EMAIL, PASSWORD = "admin@example.org", "correct horse"
MISSING = "What is the capital of France?"
NEW_ENTRY = {"book": "general", "question_en": MISSING, "answer_en": "Paris.", "question_hi": "फ़्रांस की राजधानी क्या है?"}


def register(browser, email):
    details = {"email": email, "password": PASSWORD, "keep_guest_chats": False}
    assert browser.post("/api/auth/register", json=details).status_code == 201


@pytest.fixture
def admin(client):
    """A second browser, signed in as an admin."""
    browser = TestClient(app)
    register(browser, EMAIL)
    with Session(get_engine()) as db:
        set_admin(db, EMAIL, True)
    return browser


def ask(browser, question, language="en"):
    response = browser.post("/api/chat", json={"question": question, "language": language})
    assert response.status_code == 200, response.text
    return response.json()


def vote(browser, reply, rating, comment=None):
    url = f"/api/messages/{reply['message_id']}/feedback"
    assert browser.put(url, json={"rating": rating, "comment": comment}).status_code == 200


def get(browser, path, **params):
    response = browser.get(f"/api/admin/{path}", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def handled(browser, message_id, value=True):
    assert browser.post("/api/admin/handled", json={"message_id": message_id, "handled": value}).status_code == 204


def questions(items):
    return [item["question"] for item in items]


def vectors(entry_id):
    with Session(get_engine()) as db:
        query = select(Embedding.language, Embedding.text_hash).where(Embedding.entry_id == entry_id)
        return dict(db.execute(query).all())


REQUESTS = [
    ("GET", "/api/admin/unanswered"), ("GET", "/api/admin/downvoted"), ("GET", "/api/admin/books"),
    ("GET", "/api/admin/entries"), ("GET", "/api/admin/entries/1"), ("POST", "/api/admin/entries"),
    ("PUT", "/api/admin/entries/1"), ("POST", "/api/admin/handled"), ("GET", "/api/admin/export/entries.csv"),
    ("GET", "/api/admin/export/conversations.jsonl"),
]


@pytest.mark.parametrize("method, path", REQUESTS)
def test_only_admins(client, method, path):
    body = {**NEW_ENTRY, "message_id": 1}

    assert client.request(method, path, json=body).status_code == 401  # nobody
    ask(client, MISSING)
    assert client.request(method, path, json=body).status_code == 401  # a guest
    register(client, "asha@example.org")
    assert client.request(method, path, json=body).status_code == 403  # an ordinary account


def test_making_and_unmaking_an_admin(client, admin):
    assert admin.get("/api/me").json()["admin"]

    with Session(get_engine()) as db:
        set_admin(db, "ADMIN@example.org", False)
        with pytest.raises(ValueError):
            set_admin(db, "nobody@example.org", True)

    assert not admin.get("/api/me").json()["admin"]
    assert admin.get("/api/admin/unanswered").status_code == 403


def test_an_admin_signing_in_is_told_so(client, admin):
    details = {"email": EMAIL, "password": PASSWORD}
    assert TestClient(app).post("/api/auth/login", json=details).json()["admin"]


def test_unanswered_questions_are_listed_once(client, admin):
    ask(client, MISSING)
    ask(client, "another unknown thing")
    latest = ask(client, MISSING.upper().rstrip("?"))
    ask(client, "How to do Shavasana?")  # answered: not listed

    first, second = get(admin, "unanswered")

    assert (first["question"], first["times"], first["message_id"]) == (
        "WHAT IS THE CAPITAL OF FRANCE", 2, latest["message_id"])
    assert second["question"] == "another unknown thing"
    assert first["score"] < 0.72 and not first["refused"] and not first["handled"]
    assert first["nearest"]["question"]


def test_a_refused_match_says_so(client, admin, server):
    server.replies.append("NO_ANSWER")
    ask(client, "How to do Shavasana?")

    [item] = get(admin, "unanswered")

    assert item["refused"] and item["score"] >= 0.72


def test_handled_questions_go_and_come_back(client, admin):
    ask(client, MISSING)
    latest = ask(client, MISSING)

    handled(admin, latest["message_id"])

    assert get(admin, "unanswered") == []
    [item] = get(admin, "unanswered", handled=True)
    assert item["handled"] and item["times"] == 2

    handled(admin, latest["message_id"], False)
    assert not get(admin, "unanswered")[0]["handled"]

    handled(admin, latest["message_id"])
    ask(client, MISSING)  # asked again
    [item] = get(admin, "unanswered")
    assert item["times"] == 3 and not item["handled"]


def test_down_voted_answers(client, admin):
    liked = ask(client, "What is Yoga?")
    disliked = ask(client, "How to do Shavasana?")
    vote(client, liked, 1)
    vote(client, disliked, -1, "no steps")

    [item] = get(admin, "downvoted")

    assert (item["question"], item["comment"], item["message_id"]) == (
        "How to do Shavasana?", "no steps", disliked["message_id"])
    assert item["answer"] and item["entry"]["question"] == "How to do Shavasana?"
    assert set(item) & {"user_id", "email"} == set()

    handled(admin, item["message_id"])
    assert get(admin, "downvoted") == []
    assert get(admin, "downvoted", handled=True)[0]["handled"]

    vote(client, disliked, -1, "still no steps")  # a new comment brings it back
    assert get(admin, "downvoted")[0]["comment"] == "still no steps"


def test_an_added_entry_answers_the_question(client, admin):
    assert not ask(client, MISSING)["answered"]

    response = admin.post("/api/admin/entries", json=NEW_ENTRY)

    assert response.status_code == 201, response.text
    entry = response.json()
    assert entry["imported_as"] is None and entry["edited_at"] and entry["link_problem"] == "no link"
    assert set(vectors(entry["id"])) == {"en", "hi"}
    assert ask(client, MISSING)["answered"]


def test_an_edit_is_searched_at_once_and_survives_the_import(client, admin, embedder, tmp_path):
    reply = ask(client, "How to do Shavasana?")
    vote(client, reply, -1)
    entry_id = get(admin, "downvoted")[0]["entry"]["id"]
    entry = get(admin, f"entries/{entry_id}")
    before = vectors(entry_id)

    edited = {**entry, "question_en": "How is the corpse pose done?", "question_hi": "  ",
              "answer_en": "Lie on your back.", "page": " 8 "}
    response = admin.put(f"/api/admin/entries/{entry_id}", json=edited)

    assert response.status_code == 200, response.text
    assert response.json()["question_hi"] is None and response.json()["page"] == "8"
    after = vectors(entry_id)
    assert set(after) == {"en"} and after["en"] != before["en"]  # the Hindi vector went with its question
    again = ask(client, "How is the corpse pose done?")
    assert again["answered"] and server_answer(again)

    with Session(get_engine()) as db:
        counts, _ = importer.run(db, [embedder], corrections=tmp_path / "fixes.csv")
        assert counts["kept (edited by an admin)"] == 1
        assert db.get(Entry, entry_id).answer_en == "Lie on your back."


def server_answer(reply):
    return reply["answer"] == "The model's answer."


def test_an_inactive_entry_is_not_searched(client, admin):
    entry = admin.post("/api/admin/entries", json=NEW_ENTRY).json()

    admin.put(f"/api/admin/entries/{entry['id']}", json={**entry, "active": False})

    assert not ask(client, MISSING)["answered"]


@pytest.mark.parametrize("change, message", [
    ({"question_en": "  "}, None),
    ({"answer_en": ""}, None),
    ({"book": "nothing"}, "Unknown book"),
    ({"link": "javascript:alert(1)"}, "The link cannot be used: broken link."),
    ({"link": "https://gyanbharatam.com/manuscript/view?id=9f06 fbc7"}, "The link cannot be used: broken link."),
    ({"page": "seven"}, "The page must be a number such as 7, 1.12 or 28-29."),
    ({"answer_en": f"{importer.NO_ANSWER}."}, "Write a real answer before making this entry active."),
])
def test_bad_entries_are_refused(client, admin, change, message):
    with Session(get_engine()) as db:
        before = db.scalar(select(func.count()).select_from(Entry))

    response = admin.post("/api/admin/entries", json={**NEW_ENTRY, **change})

    assert response.status_code == 422
    if message:
        assert response.json()["detail"] == message
    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(Entry)) == before


def test_finding_entries(client, admin):
    total = get(admin, "entries")["total"]
    first_page = get(admin, "entries")["items"]
    second_page = get(admin, "entries", offset=50)["items"]
    assert len(first_page) == 50 and first_page[-1]["id"] < second_page[0]["id"]

    assert get(admin, "entries", search="shavasana")["total"] >= 1
    assert get(admin, "entries", search="शवासन")["total"] >= 1
    assert get(admin, "entries", search="%_%")["total"] == 0  # taken as written
    assert 0 < get(admin, "entries", book="patanjali")["total"] < total
    inactive = get(admin, "entries", show="inactive")["items"]
    assert inactive and not any(e["active"] for e in inactive)
    missing = get(admin, "entries", show="missing_link")["items"]
    assert all(e["link_problem"] and e["book"] != "general" for e in missing)
    assert [b["code"] for b in get(admin, "books")] == ["patanjali", "hatha", "general"]
    assert admin.get("/api/admin/entries/999999").status_code == 404


def test_exporting_conversations(client, admin):
    reply = ask(client, "=HYPERLINK(1)")
    vote(client, reply, -1, "गलत")
    client.delete("/api/conversations")

    response = admin.get("/api/admin/export/conversations.csv")

    assert response.headers["content-disposition"].startswith('attachment; filename="gyan-samvaad-conversations-')
    assert response.content.startswith(b"\xef\xbb\xbf")
    [row] = csv.DictReader(io.StringIO(response.content.decode("utf-8-sig")))
    assert (row["question"], row["comment"], row["rating"], row["chat_deleted"]) == ("'=HYPERLINK(1)", "गलत", "-1", "True")
    assert not {"user_id", "email"} & set(row)

    [line] = admin.get("/api/admin/export/conversations.jsonl").text.splitlines()
    record = json.loads(line)
    assert record["question"] == "=HYPERLINK(1)" and record["rating"] == -1 and record["asked_at"]
    assert EMAIL not in line


def test_exporting_entries(client, admin):
    lines = admin.get("/api/admin/export/entries.jsonl").text.splitlines()

    assert len(lines) == get(admin, "entries")["total"]
    first = json.loads(lines[0])
    assert first["question_en"] and first["book"] and first["imported_as"]
    assert admin.get("/api/admin/export/users.csv").status_code == 422


def test_handling_leaves_other_messages_alone(client, admin):
    answered = ask(client, "How to do Shavasana?")
    ask(client, MISSING)

    handled(admin, answered["message_id"])

    with Session(get_engine()) as db:
        assert db.scalar(select(func.count()).select_from(Message).where(Message.reviewed_at.is_not(None))) == 1
    assert questions(get(admin, "unanswered")) == [MISSING]
