"""Thumbs up or down on an answer, with an optional comment.

Only the guest or account that asked can rate. A vote stays with its message when the chat is deleted.
"""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gyan_app.auth import Visitor, get_visitor
from gyan_app.db import get_session
from gyan_app.models import Conversation, Feedback, Message

router = APIRouter(prefix="/api/messages/{message_id}/feedback")


class Rating(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # history reads it from the table

    rating: Literal[1, -1]  # 1 up, -1 down
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] | None = None


def check_owner(db: Session, visitor: Visitor, message_id: int) -> None:
    """404 unless the message is in one of this visitor's chats."""
    mine = visitor.user and db.scalar(
        select(Message.id)
        .join(Conversation)
        .where(Message.id == message_id, Conversation.user_id == visitor.user.id)
    )
    if not mine:
        raise HTTPException(404, "Unknown message")


@router.put("", response_model=Rating)
def rate(message_id: int, rating: Rating, visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    """Set the vote and comment on an answer, replacing any earlier one."""
    check_owner(db, visitor, message_id)
    values = {"rating": rating.rating, "comment": rating.comment or None}
    db.execute(
        insert(Feedback)
        .values(message_id=message_id, **values)
        .on_conflict_do_update(index_elements=[Feedback.message_id], set_={**values, "updated_at": func.now()})
    )
    db.commit()
    return values


@router.delete("", status_code=204)
def remove(message_id: int, visitor: Visitor = Depends(get_visitor), db: Session = Depends(get_session)):
    check_owner(db, visitor, message_id)
    db.execute(delete(Feedback).where(Feedback.message_id == message_id))
    db.commit()
