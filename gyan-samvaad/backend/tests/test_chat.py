"""The chat API, with a stand-in embedding model and a fake model server."""

import hashlib
import json
import threading
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import importer
from app.chat import NOTHING_FOUND
from app.config import get_settings
from app.db import get_engine
from app.embeddings import Embedder
from app.main import app, get_embedder
from app.models import Conversation, Entry, Message, Source
from app.search import nearest

MODEL = "bharatgenai/Param2-Embedding-1.4B"
SHAVASANA = "How to do Shavasana?"


class FakeModel:
    """The same text gets the same vector; different texts get unrelated ones."""

    def __init__(self):
        self.same_as = {}  # text: another text it should be found as

    def encode(self, texts, **options):
        return [[b - 127.5 for b in hashlib.sha512(self.same_as.get(t, t).encode()).digest()] for t in texts]


class FakeServer:
    """Answers like an OpenAI-style server and records what it was asked."""

    def __init__(self):
        self.requests = []
        self.replies = []  # each: text, or a full choice, or an HTTP status
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                fake.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                reply = fake.replies.pop(0) if fake.replies else "The model's answer."
                if isinstance(reply, int):
                    self.send_error(reply)
                    return
                choice = reply if isinstance(reply, dict) else {"message": {"content": reply}}
                body = json.dumps({"choices": [choice]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


@pytest.fixture
def embedder():
    return Embedder(MODEL, model=FakeModel())


@pytest.fixture
def client(migrations, embedder, server, monkeypatch, tmp_path):
    command.upgrade(migrations, "head")
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setenv("SIMILARITY_THRESHOLD", "0.72")
    get_settings.cache_clear()
    corrections = tmp_path / "fixes.csv"
    link = "https://gyanbharatam.com/manuscript/view?id=9f06fbc7-3682-4966-8d7c-8fb86aaa0275"
    corrections.write_text(
        "id,corrected_link,corrected_page,corrected_shloka\n" + "".join(f"{i},{link},,\n" for i in range(1, 134)),
        encoding="utf-8",
    )
    with Session(get_engine()) as session:
        importer.run(session, [embedder], corrections=corrections)
    app.dependency_overrides[get_embedder] = lambda: embedder
    yield TestClient(app)
    app.dependency_overrides.clear()


def ask(client, question, language="en", **more):
    response = client.post("/api/chat", json={"question": question, "language": language, **more})
    assert response.status_code == 200, response.text
    return response.json()


def stored(external_id):
    with Session(get_engine()) as session:
        return session.scalar(select(Entry).where(Entry.external_id == external_id))


def saved(message_id):
    with Session(get_engine()) as session:
        return session.get(Message, message_id)


def sent(server, call=0):
    return "\n".join(m["content"] for m in server.requests[call]["messages"])


def test_model_writes_the_answer_from_the_stored_entry(client, server):
    entry = stored("patanjali:1")

    reply = ask(client, entry.question_en)

    assert (reply["answer"], reply["answer_source"], reply["answered"]) == ("The model's answer.", "model", True)
    assert reply["reference"] == {
        "book": "Patañjali Yoga Sūtra", "verse_label": "sutra", "verse": "1.1", "page": "2",
        "link": entry.reference_url,
    }
    assert reply["sanskrit"] == entry.sanskrit and reply["sanskrit_romanised"] == entry.sanskrit_romanised
    assert reply["suggestion"] and reply["suggestion"] != entry.question_en
    assert entry.answer_en in sent(server) and entry.answer_hi in sent(server)
    assert "http" not in sent(server) and entry.sanskrit not in sent(server)

    message = saved(reply["message_id"])
    assert (message.matched_entry_id, message.model, message.input_mode) == (entry.id, "openai/gpt-oss-20b", "typed")
    assert message.score == pytest.approx(1) and message.response_ms >= 0 and message.search_question is None


def test_below_the_threshold_the_model_is_not_asked(client, server):
    reply = ask(client, "What is the capital of France?")

    assert (reply["answer"], reply["answer_source"], reply["answered"]) == (NOTHING_FOUND["en"], "none", False)
    assert reply["reference"] is None and reply["sanskrit"] is None and reply["suggestion"]
    assert server.requests == []
    message = saved(reply["message_id"])
    assert message.matched_entry_id is None and message.score < 0.72 and message.model is None


def test_hindi(client, server):
    entry = stored("patanjali:1")

    reply = ask(client, entry.question_hi, "hi", input_mode="voice")

    assert entry.answer_hi in sent(server) and "Hindi" in sent(server)
    assert reply["reference"]["book"] == "पतंजलि योग सूत्र"
    assert any("ऀ" <= c <= "ॿ" for c in reply["suggestion"])
    assert saved(reply["message_id"]).input_mode == "voice"
    assert ask(client, "फ्रांस की राजधानी क्या है?", "hi")["answer"] == NOTHING_FOUND["hi"]


@pytest.mark.parametrize("reply", [
    500,
    "",
    "<think>only reasoning",
    {"message": {"content": None, "reasoning_content": "thinking"}},
    {"message": {"content": "Half an ans"}, "finish_reason": "length"},
])
def test_stored_answer_when_the_model_gives_nothing_usable(client, server, reply):
    server.replies = [reply]
    entry = stored("hatha:6")

    answer = ask(client, SHAVASANA)

    assert (answer["answer"], answer["answer_source"]) == (entry.answer_en, "stored")
    assert saved(answer["message_id"]).model is None


@pytest.mark.parametrize("url", ["", "http://127.0.0.1:1/v1"])
def test_stored_answer_without_a_model_server(client, monkeypatch, url):
    monkeypatch.setenv("LLM_BASE_URL", url)
    get_settings.cache_clear()

    answer = ask(client, SHAVASANA)

    assert (answer["answer"], answer["answer_source"]) == (stored("hatha:6").answer_en, "stored")


def test_reasoning_and_links_are_not_shown(client, server):
    server.replies = ["<think>secret</think>Lie flat on your back. See https://example.org/made-up"]

    assert ask(client, SHAVASANA)["answer"] == "Lie flat on your back. See"


def test_model_can_say_the_entry_is_about_something_else(client, server):
    server.replies = ["NO_ANSWER"]

    reply = ask(client, SHAVASANA)

    assert (reply["answer"], reply["answer_source"], reply["answered"]) == (NOTHING_FOUND["en"], "none", False)
    assert reply["reference"] is None and reply["sanskrit"] is None
    message = saved(reply["message_id"])
    assert message.matched_entry_id is None and message.model is None and message.score == pytest.approx(1)


def test_a_verse_found_by_number_is_not_refused(client, server):
    server.replies = ["NO_ANSWER"]

    reply = ask(client, "give me the 30th shloka please")

    assert reply["answered"] and reply["answer_source"] == "stored" and reply["reference"]["verse"] == "30"


def test_general_entry_has_no_reference(client):
    with Session(get_engine()) as session:
        entry = session.scalar(select(Entry).where(Entry.external_id == "hatha:134"))
        entry.answer_en, entry.active = "It warms up the whole body.", True
        session.commit()

    reply = ask(client, "What happens by performing Surya Namaskar?")

    assert reply["answered"] and reply["reference"] is None


def test_entry_that_only_holds_an_apology_is_not_an_answer(client, server):
    reply = ask(client, "What happens by performing Surya Namaskar?")

    assert not reply["answered"] and server.requests == []
    assert reply["suggestion"] != "What is benifit of Surya Namaskar?"


def test_broken_reference_link_is_left_out(client):
    with Session(get_engine()) as session:
        entry = session.scalar(select(Entry).where(Entry.external_id == "hatha:6"))
        entry.reference_problem, entry.reference_url = "broken link", "https://broken"
        session.commit()

    assert ask(client, SHAVASANA)["reference"]["link"] is None


def test_inactive_entry_is_not_used(client, embedder):
    with Session(get_engine()) as session:
        session.scalar(select(Entry).where(Entry.external_id == "hatha:6")).active = False
        session.commit()
        [vector] = embedder.embed_queries([SHAVASANA])
        assert all(e.external_id != "hatha:6" for e, _ in nearest(session, MODEL, vector, 500))

    assert not ask(client, SHAVASANA)["answered"]


def test_numbered_verse_is_looked_up_by_number(client):
    reply = ask(client, "give me the 30th shloka please")

    assert reply["answered"] and reply["reference"]["verse"] == "30"
    assert reply["reference"]["verse_label"] == "shloka"


def test_missing_verse_is_not_replaced_by_a_similar_one(client, server):
    reply = ask(client, "What is the 80th shloka?")

    assert not reply["answered"] and server.requests == []
    assert saved(reply["message_id"]).score is None


def test_follow_up_is_rewritten_and_searched_again(client, server):
    first = ask(client, "What happens by performing Shavasana?")
    server.requests.clear()
    server.replies = [f'"{SHAVASANA}"', "Lie on your back."]

    reply = ask(client, "How do I do it?", conversation_id=first["conversation_id"])

    assert reply["answered"] and reply["answer"] == "Lie on your back."
    assert f"User's question: {SHAVASANA}" in sent(server, 1)
    assert reply["conversation_id"] == first["conversation_id"]
    assert "What happens by performing Shavasana?" in sent(server, 0)  # the rewrite sees the history
    assert "The model's answer." in sent(server, 1)  # and so does the answer
    message = saved(reply["message_id"])
    assert (message.question, message.search_question) == ("How do I do it?", SHAVASANA)
    assert message.matched_entry_id == stored("hatha:6").id


def test_follow_up_is_rewritten_even_if_it_would_match_something(client, server, embedder):
    first = ask(client, SHAVASANA)
    server.requests.clear()
    server.replies = [SHAVASANA, "Lie on your back."]
    embedder.model.same_as["How do I do it?"] = "What is Yoga?"  # close to the wrong entry

    reply = ask(client, "How do I do it?", conversation_id=first["conversation_id"])

    assert saved(reply["message_id"]).matched_entry_id == stored("hatha:6").id


@pytest.mark.parametrize("question", ["What is Yoga?", "what is yoga", "योग क्या है ?"])
def test_a_stored_question_is_not_rewritten(client, server, question):
    first = ask(client, SHAVASANA)
    server.requests.clear()

    ask(client, question.replace(" ?", "?"), conversation_id=first["conversation_id"])

    assert all("complete follow-up questions" not in r["messages"][0]["content"] for r in server.requests)


def test_follow_up_without_the_model_is_searched_as_asked(client, server, monkeypatch, embedder):
    first = ask(client, SHAVASANA)
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1/v1")
    get_settings.cache_clear()
    embedder.model.same_as["How do I do it?"] = SHAVASANA

    reply = ask(client, "How do I do it?", conversation_id=first["conversation_id"])

    assert reply["answer_source"] == "stored" and saved(reply["message_id"]).search_question is None


def test_unrelated_follow_up_stays_unanswered(client, server):
    first = ask(client, SHAVASANA)
    server.requests.clear()
    server.replies = ["What is the capital of France?"]

    reply = ask(client, "What is the capital of France?", conversation_id=first["conversation_id"])

    assert not reply["answered"] and len(server.requests) == 1  # asked to rewrite, not to answer
    assert saved(reply["message_id"]).search_question is None


def test_first_question_is_never_rewritten(client, server):
    ask(client, "How do I do it?")

    assert server.requests == []


def test_unknown_or_deleted_conversation(client):
    def status(conversation_id):
        body = {"question": "Q?", "language": "en", "conversation_id": conversation_id}
        return client.post("/api/chat", json=body).status_code

    assert status(str(uuid.uuid4())) == 404
    conversation_id = ask(client, SHAVASANA)["conversation_id"]
    with Session(get_engine()) as session:
        session.get(Conversation, uuid.UUID(conversation_id)).deleted_at = datetime.now(timezone.utc)
        session.commit()
    assert status(conversation_id) == 404


@pytest.mark.parametrize("body", [
    {"question": "   ", "language": "en"},
    {"question": "x" * 1001, "language": "en"},
    {"question": "Q?", "language": "fr"},
    {"question": "Q?"},
])
def test_invalid_requests_are_refused(client, body):
    assert client.post("/api/chat", json=body).status_code == 422
