"""The tables: migrations, the rules the database enforces, and vector search."""

from datetime import datetime, timezone

import pytest
from alembic import command
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gyan_app.db import get_engine
from gyan_app.models import Conversation, Embedding, Entry, Feedback, Message, Source, User

TABLES = {"users", "sources", "qa_entries", "qa_embeddings", "conversations", "messages", "feedback", "user_sessions"}


@pytest.fixture
def session(migrations):
    command.upgrade(migrations, "head")
    with Session(get_engine()) as session:
        yield session


def add(session, *rows):
    session.add_all(rows)
    session.commit()
    return rows[0]


def rejected(session, row):
    with pytest.raises(IntegrityError):
        add(session, row)
    session.rollback()


def entry(session, external_id="1"):
    source = session.scalar(select(Source).where(Source.code == "hatha")) or add(
        session, Source(code="hatha", name_en="Haṭha Yoga Pradīpikā", name_hi="हठ योग प्रदीपिका", verse_label="shloka")
    )
    return add(session, Entry(source_id=source.id, external_id=external_id, question_en="Q?", answer_en="A"))


def message(session, user=None, **values):
    conversation = add(session, Conversation(user_id=user.id if user else None))
    values = {"language": "en", "question": "Q?", "answer": "A", "answer_source": "stored", **values}
    return add(session, Message(conversation_id=conversation.id, **values))


def member(session, email="a@example.org"):
    return add(session, User(email=email, password_hash="x", role="user"))


def test_migrations_create_the_tables_and_match_the_models(migrations):
    command.upgrade(migrations, "head")
    assert TABLES <= set(inspect(get_engine()).get_table_names())
    command.check(migrations)  # raises if the models differ from the database
    command.downgrade(migrations, "base")
    assert not TABLES & set(inspect(get_engine()).get_table_names())
    command.upgrade(migrations, "head")


def test_a_guest_can_sign_up_and_keep_history(session):
    guest = add(session, User())
    assert guest.role == "guest"
    asked = message(session, guest)
    guest.email, guest.password_hash, guest.role = "a@example.org", "x", "user"
    session.commit()
    assert session.get(Conversation, asked.conversation_id).user_id == guest.id


def test_user_rules(session):
    member(session, "a@example.org")
    rejected(session, User(email="A@Example.org", password_hash="x", role="user"))  # same address
    rejected(session, User(email="b@example.org", role="user"))  # no password
    rejected(session, User(email="c@example.org", password_hash="x"))  # guest with an email
    rejected(session, User(role="user"))  # user without one
    rejected(session, User(email="d@example.org", password_hash="x", role="owner"))


def test_entry_ids_are_unique_within_a_book(session):
    first = entry(session, "1")
    rejected(session, Entry(source_id=first.source_id, external_id="1", question_en="Q", answer_en="A"))
    add(session, Entry(source_id=first.source_id, question_en="Added by hand", answer_en="A"))
    add(session, Entry(source_id=first.source_id, question_en="And another", answer_en="A"))


@pytest.mark.parametrize("values", [
    {"language": "fr"},
    {"input_mode": "video"},
    {"answer_source": "guess"},
    {"answer_source": "model"},  # no model name
    {"answer_source": "stored", "model": "openai/gpt-oss-20b"},  # not written by it
    {"response_ms": -1},
])
def test_message_rules(session, values):
    with pytest.raises(IntegrityError):
        message(session, **values)


def test_feedback_rules(session):
    asked = message(session)
    rejected(session, Feedback(message_id=asked.id, rating=2))
    add(session, Feedback(message_id=asked.id, rating=-1, comment="wrong book"))
    rejected(session, Feedback(message_id=asked.id, rating=1))  # one per message


def test_deleting_history_keeps_the_messages_unlinked(session):
    user = member(session)
    asked = message(session, user)
    conversation = session.get(Conversation, asked.conversation_id)
    now = datetime.now(timezone.utc)
    conversation.deleted_at = now  # still linked: not allowed
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()
    conversation.user_id, conversation.deleted_at = None, now
    session.commit()
    assert session.scalar(select(func.count()).select_from(Message)) == 1
    assert not session.scalars(select(Conversation).where(Conversation.user_id == user.id)).all()


def test_removing_a_user_unlinks_their_conversations(session):
    user = member(session)
    asked = message(session, user)
    session.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})
    session.commit()
    session.expire_all()
    assert session.get(Conversation, asked.conversation_id).user_id is None


def test_deleting_an_entry_keeps_messages_and_removes_its_vectors(session):
    stored = entry(session)
    add(session, Embedding(entry_id=stored.id, language="en", model="m", text_hash="h", embedding=[1.0, 0.0]))
    asked = message(session, matched_entry_id=stored.id, suggested_entry_id=stored.id)
    session.delete(stored)
    session.commit()
    session.expire_all()
    assert session.get(Message, asked.id).matched_entry_id is None
    assert session.scalar(select(func.count()).select_from(Embedding)) == 0


@pytest.mark.parametrize("model, size", [("BAAI/bge-m3", 1024), ("bharatgenai/Param2-Embedding-1.4B", 2048)])
def test_vectors_of_both_models_can_be_searched(session, model, size):
    near, far = entry(session, "1"), entry(session, "2")
    for stored, position in ((near, 0), (far, 1)):
        vector = [0.0] * size
        vector[position] = 1.0
        add(session, Embedding(entry_id=stored.id, language="en", model=model, text_hash="h", embedding=vector))
    # a vector of another size from another model must not get in the way
    add(session, Embedding(entry_id=far.id, language="en", model="other", text_hash="h", embedding=[1.0, 0.0]))

    query = [1.0] + [0.0] * (size - 1)
    score = (1 - Embedding.embedding.cosine_distance(query)).label("score")
    found = session.execute(
        select(Embedding.entry_id, score).where(Embedding.model == model).order_by(score.desc())
    ).all()
    assert [row.entry_id for row in found] == [near.id, far.id]
    assert found[0].score == pytest.approx(1.0)


def test_one_vector_per_entry_language_and_model(session):
    stored = entry(session)
    values = {"entry_id": stored.id, "language": "en", "model": "m", "text_hash": "h", "embedding": [1.0]}
    add(session, Embedding(**values))
    rejected(session, Embedding(**values))
