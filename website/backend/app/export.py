"""Download the entries, or every question with its answer and rating, as CSV or JSONL.

Neither says who asked.
"""

import csv
import io
import json
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.db import get_session
from app.models import Conversation, Entry, Feedback, Message, Source

router = APIRouter(prefix="/api/admin/export", dependencies=[Depends(require_admin)])

MEDIA_TYPES = {"csv": "text/csv; charset=utf-8", "jsonl": "application/x-ndjson; charset=utf-8"}


def entries(db: Session):
    """The columns and rows of the entries."""
    columns = (
        Entry.id, Entry.external_id.label("imported_as"), Source.code.label("book"), Entry.question_en,
        Entry.question_hi, Entry.answer_en, Entry.answer_hi, Entry.sanskrit, Entry.sanskrit_romanised,
        Entry.reference_url.label("link"), Entry.page_number.label("page"), Entry.verse_number.label("verse"),
        Entry.active, Entry.edited_at,
    )
    return db.execute(select(*columns).join(Source).order_by(Entry.id))


def conversations(db: Session):
    """Every question asked, in order, deleted chats included."""
    columns = (
        Message.conversation_id, Message.id.label("message_id"), Message.created_at.label("asked_at"),
        Message.language, Message.input_mode, Message.question, Message.search_question.label("searched_as"),
        Message.answer, Message.answer_source, Message.model, Message.score, Message.response_ms,
        Message.matched_entry_id.label("entry_id"), Source.code.label("book"), Entry.verse_number.label("verse"),
        Feedback.rating, Feedback.comment, Conversation.deleted_at.is_not(None).label("chat_deleted"),
    )
    return db.execute(
        select(*columns)
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .outerjoin(Entry, Entry.id == Message.matched_entry_id)
        .outerjoin(Source, Source.id == Entry.source_id)
        .outerjoin(Feedback, Feedback.message_id == Message.id)
        .order_by(Message.id)
    )


def _plain(value):
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)  # conversation ids


def _cell(value):
    """A spreadsheet would run text that starts like a formula: what users type must not."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{value}"
    return value.isoformat() if isinstance(value, datetime) else value


def as_csv(names: list[str], rows) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(names)
    writer.writerows([_cell(value) for value in row] for row in rows)
    return out.getvalue().encode("utf-8-sig")  # the mark at the start makes Excel read Hindi


def as_jsonl(names: list[str], rows) -> bytes:
    lines = (json.dumps(dict(zip(names, row)), ensure_ascii=False, default=_plain) + "\n" for row in rows)
    return "".join(lines).encode()


@router.get("/{what}.{kind}")
def download(what: Literal["entries", "conversations"], kind: Literal["csv", "jsonl"], db: Session = Depends(get_session)):
    result = {"entries": entries, "conversations": conversations}[what](db)
    content = {"csv": as_csv, "jsonl": as_jsonl}[kind](list(result.keys()), result)
    name = f"gyan-samvaad-{what}-{date.today().isoformat()}.{kind}"
    return Response(content, media_type=MEDIA_TYPES[kind], headers={"Content-Disposition": f'attachment; filename="{name}"'})
