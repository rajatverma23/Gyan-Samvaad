"""The admin page's requests: questions that need attention, and editing the stored entries.

Nothing here says who asked a question.
"""

import re
import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, BeforeValidator, StringConstraints
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.config import Settings, get_settings
from app.db import get_session
from app.embeddings import Embedder, get_embedder
from app.importer import NO_ANSWER, embed_entries
from app.models import Entry, Feedback, Message, Source
from app.references import NUMBER, link_problem

router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_admin)])

LIST_LIMIT = 200
PAGE_SIZE = 50
# Questions that differ only in capitals or the ending are listed once
SAME_QUESTION = func.rtrim(func.lower(Message.question), "?।.! ")


class EntryRef(BaseModel):
    id: int
    question: str


class Unanswered(BaseModel):
    message_id: int  # the latest time it was asked
    question: str
    searched_as: str | None
    language: str
    times: int
    last_asked: datetime
    score: float | None  # of the best match
    refused: bool  # the match was close enough, and the model judged it off-topic
    nearest: EntryRef | None  # what was suggested to the asker
    handled: bool


class DownVoted(BaseModel):
    message_id: int
    question: str
    searched_as: str | None
    language: str
    answer: str
    answer_source: str
    score: float | None
    comment: str | None
    asked_at: datetime
    voted_at: datetime
    entry: EntryRef | None  # the one that was answered from
    handled: bool


class Handled(BaseModel):
    message_id: int
    handled: bool = True


def _refs(db: Session, ids: set[int | None]) -> dict[int, EntryRef]:
    entries = db.scalars(select(Entry).where(Entry.id.in_(ids - {None})))
    return {e.id: EntryRef(id=e.id, question=e.question_en) for e in entries}


@router.get("/unanswered", response_model=list[Unanswered])
def unanswered(
    handled: bool = False, db: Session = Depends(get_session), settings: Settings = Depends(get_settings)
):
    """Questions nothing was found for, each once, latest first. `handled` shows those too."""
    waiting = func.count().filter(Message.reviewed_at.is_(None))
    query = (
        select(func.max(Message.id).label("latest"), func.count().label("times"), waiting.label("waiting"))
        .where(Message.answer_source == "none")
        .group_by(SAME_QUESTION)
        .order_by(func.max(Message.id).desc())
        .limit(LIST_LIMIT)
    )
    if not handled:
        query = query.having(waiting > 0)
    groups = db.execute(query).all()
    latest = {m.id: m for m in db.scalars(select(Message).where(Message.id.in_([g.latest for g in groups])))}
    nearest = _refs(db, {m.suggested_entry_id for m in latest.values()})
    items = []
    for group in groups:
        message = latest[group.latest]
        items.append(Unanswered(
            message_id=message.id,
            question=message.question,
            searched_as=message.search_question,
            language=message.language,
            times=group.times,
            last_asked=message.created_at,
            score=message.score,
            refused=message.score is not None and message.score >= settings.similarity_threshold,
            nearest=nearest.get(message.suggested_entry_id),
            handled=group.waiting == 0,
        ))
    return items


@router.get("/downvoted", response_model=list[DownVoted])
def down_voted(handled: bool = False, db: Session = Depends(get_session)):
    """Answers with a thumbs down, latest vote first."""
    # A vote or comment made after it was handled brings it back
    waiting = or_(Message.reviewed_at.is_(None), Feedback.updated_at > Message.reviewed_at)
    query = (
        select(Message, Feedback, waiting.label("waiting"))
        .join(Feedback, Feedback.message_id == Message.id)
        .where(Feedback.rating == -1)
        .order_by(Feedback.updated_at.desc(), Message.id.desc())
        .limit(LIST_LIMIT)
    )
    if not handled:
        query = query.where(waiting)
    rows = db.execute(query).all()
    entries = _refs(db, {row.Message.matched_entry_id for row in rows})
    return [
        DownVoted(
            message_id=m.id,
            question=m.question,
            searched_as=m.search_question,
            language=m.language,
            answer=m.answer,
            answer_source=m.answer_source,
            score=m.score,
            comment=vote.comment,
            asked_at=m.created_at,
            voted_at=vote.updated_at,
            entry=entries.get(m.matched_entry_id),
            handled=not is_waiting,
        )
        for m, vote, is_waiting in rows
    ]


@router.post("/handled", status_code=204)
def mark_handled(body: Handled, db: Session = Depends(get_session)):
    """Take a question off both lists, or put it back."""
    message = db.get(Message, body.message_id)
    if message is None:
        raise HTTPException(404, "Unknown message")
    which = Message.id == message.id
    if message.answer_source == "none":
        # Every earlier time it went unanswered, too: the list shows them as one
        key = db.scalar(select(SAME_QUESTION).where(Message.id == message.id))
        which = or_(which, (Message.answer_source == "none") & (SAME_QUESTION == key) & (Message.id < message.id))
    db.execute(update(Message).where(which).values(reviewed_at=func.now() if body.handled else None))
    db.commit()


# Entries


def _blank_to_none(value):
    return (value.strip() or None) if isinstance(value, str) else value


def _optional(max_length: int):
    return Annotated[
        Annotated[str, StringConstraints(max_length=max_length)] | None, BeforeValidator(_blank_to_none)
    ]


def _required(max_length: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)]


class EntryFields(BaseModel):
    book: str
    question_en: _required(1000)
    question_hi: _optional(1000) = None
    answer_en: _required(20000)
    answer_hi: _optional(20000) = None
    sanskrit: _optional(5000) = None
    sanskrit_romanised: _optional(5000) = None
    link: _optional(500) = None
    page: _optional(20) = None
    verse: _optional(20) = None
    active: bool = True


class EntryOut(EntryFields):
    id: int
    imported_as: str | None  # file and id; none if added here
    link_problem: str | None
    edited_at: datetime | None


class Summary(BaseModel):
    id: int
    book: str
    question_en: str
    question_hi: str | None
    active: bool
    link_problem: str | None
    edited_at: datetime | None


class Found(BaseModel):
    total: int
    items: list[Summary]


class Book(BaseModel):
    code: str
    name: str


@router.get("/books", response_model=list[Book])
def books(db: Session = Depends(get_session)):
    return [Book(code=s.code, name=s.name_en) for s in db.scalars(select(Source).order_by(Source.id))]


@router.get("/entries", response_model=Found)
def entries(
    search: Annotated[str, Query(max_length=200)] = "",
    book: str = "",
    show: Literal["all", "inactive", "missing_link"] = "all",
    offset: Annotated[int, Query(ge=0)] = 0,
    db: Session = Depends(get_session),
):
    query = select(Entry, Source.code).join(Source)
    if search.strip():
        columns = (Entry.question_en, Entry.question_hi, Entry.answer_en, Entry.answer_hi)
        query = query.where(or_(*(c.icontains(search.strip(), autoescape=True) for c in columns)))
    if book:
        query = query.where(Source.code == book)
    if show == "inactive":
        query = query.where(~Entry.active)
    elif show == "missing_link":
        query = query.where(Entry.reference_problem.is_not(None), Source.code != "general")
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(Entry.id).offset(offset).limit(PAGE_SIZE))
    return Found(total=total, items=[
        Summary(id=e.id, book=code, question_en=e.question_en, question_hi=e.question_hi,
                active=e.active, link_problem=e.reference_problem, edited_at=e.edited_at)
        for e, code in rows
    ])


def _out(db: Session, entry: Entry) -> EntryOut:
    return EntryOut.model_construct(
        id=entry.id,
        imported_as=entry.external_id,
        book=db.get(Source, entry.source_id).code,
        question_en=entry.question_en,
        question_hi=entry.question_hi,
        answer_en=entry.answer_en,
        answer_hi=entry.answer_hi,
        sanskrit=entry.sanskrit,
        sanskrit_romanised=entry.sanskrit_romanised,
        link=entry.reference_url,
        page=entry.page_number,
        verse=entry.verse_number,
        link_problem=entry.reference_problem,
        active=entry.active,
        edited_at=entry.edited_at,
    )


def _entry(db: Session, entry_id: int) -> Entry:
    entry = db.get(Entry, entry_id)
    if entry is None:
        raise HTTPException(404, "Unknown entry")
    return entry


def _save(db: Session, embedder: Embedder, entry: Entry, fields: EntryFields) -> EntryOut:
    """Check the fields, store them, and make the search vectors again."""
    source = db.scalar(select(Source).where(Source.code == fields.book))
    if source is None:
        raise HTTPException(422, "Unknown book")
    if fields.link and (problem := link_problem(fields.link)):
        raise HTTPException(422, f"The link cannot be used: {problem}.")
    for name, value in (("page", fields.page), ("verse", fields.verse)):
        if value and not re.fullmatch(NUMBER, value):
            raise HTTPException(422, f"The {name} must be a number such as 7, 1.12 or 28-29.")
    if fields.active and NO_ANSWER in fields.answer_en:
        raise HTTPException(422, "Write a real answer before making this entry active.")

    entry.source_id = source.id
    for column in ("question_en", "question_hi", "answer_en", "answer_hi", "sanskrit", "sanskrit_romanised", "active"):
        setattr(entry, column, getattr(fields, column))
    entry.reference_url = fields.link
    entry.reference_problem = None if fields.link else "no link"
    entry.page_number, entry.verse_number = fields.page, fields.verse
    entry.edited_at = func.now()  # the import now leaves it alone
    db.add(entry)
    db.flush()
    embed_entries(db, embedder, [entry.id])
    db.commit()
    return _out(db, entry)


@router.get("/entries/{entry_id}", response_model=EntryOut)
def read_entry(entry_id: int, db: Session = Depends(get_session)):
    return _out(db, _entry(db, entry_id))


@router.post("/entries", response_model=EntryOut, status_code=201)
def add_entry(fields: EntryFields, db: Session = Depends(get_session), embedder: Embedder = Depends(get_embedder)):
    return _save(db, embedder, Entry(), fields)


@router.put("/entries/{entry_id}", response_model=EntryOut)
def edit_entry(
    entry_id: int,
    fields: EntryFields,
    db: Session = Depends(get_session),
    embedder: Embedder = Depends(get_embedder),
):
    return _save(db, embedder, _entry(db, entry_id), fields)
