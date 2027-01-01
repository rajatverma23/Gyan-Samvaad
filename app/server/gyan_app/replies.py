"""What the API sends back for one question."""

import uuid
from typing import Literal

from pydantic import BaseModel

from gyan_app.chat import Reply


class Reference(BaseModel):
    book: str
    verse_label: str | None  # "sutra" or "shloka"
    verse: str | None
    page: str | None
    link: str | None


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    message_id: int
    answer: str
    answered: bool
    answer_source: Literal["model", "stored", "none"]
    reference: Reference | None
    sanskrit: str | None
    sanskrit_romanised: str | None
    suggestion: str | None  # a question the user might ask next


def to_response(reply: Reply, language: str) -> ChatResponse:
    message, entry, source = reply.message, reply.entry, reply.source
    reference = None
    if entry and source.code != "general":
        reference = Reference(
            book=source.name_hi if language == "hi" else source.name_en,
            verse_label=source.verse_label,
            verse=entry.verse_number,
            page=entry.page_number,
            link=None if entry.reference_problem else entry.reference_url,
        )
    return ChatResponse(
        conversation_id=message.conversation_id,
        message_id=message.id,
        answer=message.answer,
        answered=message.answer_source != "none",
        answer_source=message.answer_source,
        reference=reference,
        sanskrit=entry.sanskrit if entry else None,
        sanskrit_romanised=entry.sanskrit_romanised if entry else None,
        suggestion=reply.suggestion,
    )
