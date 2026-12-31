"""The database tables. After a change, add a migration:

    alembic revision --autogenerate -m "what changed"
"""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, SmallInteger, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

LANGUAGES = "language IN ('en', 'hi')"


def created_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def updated_at() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class User(Base):
    """A person. A guest has no email or password; signing up adds them to the same row."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str | None] = mapped_column(Text)
    password_hash: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, server_default="guest")
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        CheckConstraint("role IN ('guest', 'user', 'admin')", name="role"),
        CheckConstraint("(role = 'guest') = (email IS NULL)", name="guest_has_no_email"),
        CheckConstraint("(email IS NULL) = (password_hash IS NULL)", name="email_with_password"),
        Index("uq_users_email_lower", func.lower(email), unique=True),
    )


class UserSession(Base):
    """A signed-in browser, or a guest's. Only a hash of the token in its cookie is stored."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = created_at()
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Source(Base):
    """A book, or "general" for entries that belong to none."""

    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(Text, unique=True)  # 'patanjali', 'hatha'
    name_en: Mapped[str] = mapped_column(Text)
    name_hi: Mapped[str] = mapped_column(Text)
    verse_label: Mapped[str | None] = mapped_column(Text)  # none for 'general'

    __table_args__ = (CheckConstraint("verse_label IN ('sutra', 'shloka')", name="verse_label"),)


class Entry(Base):
    """A stored question and answer."""

    __tablename__ = "qa_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    external_id: Mapped[str | None] = mapped_column(Text)  # file and id, e.g. "hatha:134"; none if added by an admin
    entry_type: Mapped[str] = mapped_column(Text, server_default="")
    question_en: Mapped[str] = mapped_column(Text)
    question_hi: Mapped[str | None] = mapped_column(Text)
    answer_en: Mapped[str] = mapped_column(Text)
    answer_hi: Mapped[str | None] = mapped_column(Text)
    sanskrit: Mapped[str | None] = mapped_column(Text)
    sanskrit_romanised: Mapped[str | None] = mapped_column(Text)

    reference_raw: Mapped[str] = mapped_column(Text, server_default="")
    reference_url: Mapped[str | None] = mapped_column(Text)
    page_number: Mapped[str | None] = mapped_column(Text)
    verse_number: Mapped[str | None] = mapped_column(Text)
    reference_problem: Mapped[str | None] = mapped_column(Text)  # empty when the reference is usable

    active: Mapped[bool] = mapped_column(server_default=text("true"))
    edited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # set by an admin edit
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()

    __table_args__ = (UniqueConstraint("source_id", "external_id"),)


class Embedding(Base):
    """The vector of one question, in one language, from one model."""

    __tablename__ = "qa_embeddings"

    id: Mapped[int] = mapped_column(primary_key=True)
    entry_id: Mapped[int] = mapped_column(ForeignKey("qa_entries.id", ondelete="CASCADE"))
    language: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    text_hash: Mapped[str] = mapped_column(Text)  # of the text and model revision, to skip unchanged ones
    embedding = mapped_column(Vector(), nullable=False)  # no fixed size: models differ
    created_at: Mapped[datetime] = created_at()

    __table_args__ = (
        UniqueConstraint("entry_id", "language", "model"),
        CheckConstraint(LANGUAGES, name="language"),
    )


class Conversation(Base):
    """A chat. Deleting history removes the user from it and keeps the messages."""

    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    created_at: Mapped[datetime] = created_at()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (CheckConstraint("deleted_at IS NULL OR user_id IS NULL", name="deleted_is_unlinked"),)


class Message(Base):
    """One question and its answer."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    language: Mapped[str] = mapped_column(Text)
    input_mode: Mapped[str] = mapped_column(Text, server_default="typed")
    question: Mapped[str] = mapped_column(Text)
    search_question: Mapped[str | None] = mapped_column(Text)  # a follow-up as rewritten for search
    answer: Mapped[str] = mapped_column(Text)
    matched_entry_id: Mapped[int | None] = mapped_column(
        ForeignKey("qa_entries.id", ondelete="SET NULL"), index=True
    )
    suggested_entry_id: Mapped[int | None] = mapped_column(ForeignKey("qa_entries.id", ondelete="SET NULL"))
    score: Mapped[float | None]
    answer_source: Mapped[str] = mapped_column(Text)  # 'none' means unanswered
    model: Mapped[str | None] = mapped_column(Text)
    response_ms: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # marked handled by an admin

    __table_args__ = (
        CheckConstraint(LANGUAGES, name="language"),
        CheckConstraint("input_mode IN ('typed', 'voice')", name="input_mode"),
        CheckConstraint("answer_source IN ('model', 'stored', 'none')", name="answer_source"),
        CheckConstraint("(answer_source = 'model') = (model IS NOT NULL)", name="model_answer_names_model"),
        CheckConstraint("response_ms >= 0", name="response_ms"),
    )


class Feedback(Base):
    """Thumbs up or down on a message."""

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), unique=True)
    rating: Mapped[int] = mapped_column(SmallInteger)  # 1 up, -1 down
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = created_at()
    updated_at: Mapped[datetime] = updated_at()

    __table_args__ = (CheckConstraint("rating IN (-1, 1)", name="rating"),)
