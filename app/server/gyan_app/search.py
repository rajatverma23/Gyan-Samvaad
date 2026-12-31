"""Find the stored questions closest to a question vector."""

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from gyan_app.models import Embedding, Entry, Source


def _closest(model: str, vector: list[float]) -> Select:
    """Active entries with their distance, closest first. Both languages of an entry are searched."""
    distance = func.min(Embedding.embedding.cosine_distance(vector))
    return (
        select(Entry, distance)
        .join(Embedding, Embedding.entry_id == Entry.id)
        .where(Embedding.model == model, Entry.active)
        .group_by(Entry.id)
        .order_by(distance, Entry.id)
    )


def nearest(session: Session, model: str, vector: list[float], k: int = 3) -> list[tuple[Entry, float]]:
    """The k closest entries with their similarity."""
    return [(entry, 1 - d) for entry, d in session.execute(_closest(model, vector).limit(k))]


def by_verse(
    session: Session, model: str, vector: list[float], book: str, verse: str
) -> tuple[Entry, float] | None:
    """Of the entries quoting this verse of this book, the one closest to the question."""
    query = _closest(model, vector).join(Source).where(Source.code == book, Entry.verse_number == verse)
    row = session.execute(query.limit(1)).first()
    return (row[0], 1 - row[1]) if row else None
