"""A visitor's past chats: list, open and delete.

Deleting keeps the messages, to improve the answers, and removes every link to the person.
"""

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from gyan_app.auth import Visitor, get_visitor
from gyan_app.chat import Reply
from gyan_app.db import get_session
from gyan_app.feedback import Rating
from gyan_app.models import Conversation, Entry, Feedback, Message, Source
from gyan_app.replies import ChatResponse, to_response

router = APIRouter(prefix="/api/conversations")

LIST_LIMIT = 200


class Summary(BaseModel):
    id: uuid.UUID
    title: str  # the first question
    language: str
    questions: int
    updated_at: datetime


class Exchange(BaseModel):
    question: str
    language: str
    reply: ChatResponse
    feedback: Rating | None


class Chat(BaseModel):
    id: uuid.UUID
    messages: list[Exchange]


def unlink(db: Session, user_id: int, conversation_id: uuid.UUID | None = None) -> None:
    """Delete one chat, or all of them, from a person's history. The caller commits."""
    statement = update(Conversation).where(Conversation.user_id == user_id)
    if conversation_id:
        statement = statement.where(Conversation.id == conversation_id)
    db.execute(statement.values(user_id=None, deleted_at=func.now()))


def owned(db: Session, visitor: Visitor, conversation_id: uuid.UUID) -> Conversation:
    """The conversation, if it is this visitor's. Anyone else's looks like it does not exist."""
    conversation = db.get(Conversation, conversation_id)
    if visitor.user is None or conversation is None or conversation.user_id != visitor.user.id:
        raise HTTPException(404, "Unknown conversation")
    return conversation


@router.get("", response_model=list[Summary])
def list_chats(visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    if visitor.user is None:
        return []
    totals = (
        select(
            Message.conversation_id,
            func.min(Message.id).label("first"),
            func.count().label("questions"),
            func.max(Message.created_at).label("updated_at"),
        )
        .join(Conversation)
        .where(Conversation.user_id == visitor.user.id, Conversation.deleted_at.is_(None))
        .group_by(Message.conversation_id)
        .subquery()
    )
    rows = db.execute(
        select(totals, Message.question, Message.language)
        .join(Message, Message.id == totals.c.first)
        .order_by(totals.c.updated_at.desc(), totals.c.first.desc())
        .limit(LIST_LIMIT)
    )
    return [
        Summary(id=r.conversation_id, title=r.question, language=r.language,
                questions=r.questions, updated_at=r.updated_at)
        for r in rows
    ]


def as_reply(db: Session, message: Message) -> Reply:
    """A stored message as it was first shown. The reference is as the entry stands today."""
    entry = db.get(Entry, message.matched_entry_id) if message.matched_entry_id else None
    source = db.get(Source, entry.source_id) if entry else None
    suggested = db.get(Entry, message.suggested_entry_id) if message.suggested_entry_id else None
    text = suggested and ((message.language == "hi" and suggested.question_hi) or suggested.question_en)
    return Reply(message, entry, source, text)


@router.get("/{conversation_id}", response_model=Chat)
def open_chat(conversation_id: uuid.UUID, visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    owned(db, visitor, conversation_id)
    messages = db.scalars(
        select(Message).where(Message.conversation_id == conversation_id).order_by(Message.id)
    )
    votes = {
        vote.message_id: vote
        for vote in db.scalars(select(Feedback).join(Message).where(Message.conversation_id == conversation_id))
    }
    return Chat(id=conversation_id, messages=[
        Exchange(question=m.question, language=m.language, reply=to_response(as_reply(db, m), m.language),
                 feedback=votes.get(m.id))
        for m in messages
    ])


@router.delete("/{conversation_id}", status_code=204)
def delete_chat(conversation_id: uuid.UUID, visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    owned(db, visitor, conversation_id)
    unlink(db, visitor.user.id, conversation_id)
    db.commit()


@router.delete("", status_code=204)
def delete_all_chats(visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    if visitor.user:
        unlink(db, visitor.user.id)
        db.commit()
