"""Answer one question and store it.

In an ongoing chat the model first completes the question ("how do I do it?" names its pose).
The stored entry closest to the question is then found. Below the similarity threshold nothing is
answered and the model is not asked for an answer. Otherwise the model writes the answer from that entry alone, or
says that the entry is about something else, which counts as nothing found. If the model is
unavailable the stored answer is returned as it is.
"""

import logging
import re
import time
import uuid
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from gyan_app.config import Settings
from gyan_app.embeddings import Embedder
from gyan_app.llm import LLM, LLMUnavailable
from gyan_app.models import Conversation, Entry, Message, Source
from gyan_app.prompts import NOT_ANSWERED, answer_messages, rewrite_messages
from gyan_app.search import by_verse, nearest
from gyan_app.verses import parse_verse_request

log = logging.getLogger("uvicorn.error")

HISTORY_TURNS = 3
CANDIDATES = 20  # enough to find a suggestion that is not a rewording of the answer
NOTHING_FOUND = {
    "en": "I'm sorry, I couldn't find an answer to your question in the yoga texts I have.",
    "hi": "क्षमा करें, मुझे आपके प्रश्न का उत्तर मेरे पास उपलब्ध योग ग्रंथों में नहीं मिला।",
}


class UnknownConversation(Exception):
    pass


@dataclass
class Found:
    match: Entry | None  # the entry to answer from
    score: float | None
    ranked: list[tuple[Entry, float]]  # closest entries, for the suggestion
    by_number: bool = False  # a verse looked up by its number is certainly the right entry


@dataclass
class Reply:
    message: Message
    entry: Entry | None
    source: Source | None
    suggestion: str | None


def find(session: Session, embedder: Embedder, text: str, threshold: float) -> Found:
    verse_request = parse_verse_request(text)
    [vector] = embedder.embed_queries([text])
    ranked = nearest(session, embedder.name, vector, CANDIDATES)
    if verse_request:
        # A numbered verse is either in the data or not: similarity must not pick another one
        hit = by_verse(session, embedder.name, vector, *verse_request)
        return Found(hit[0] if hit else None, hit[1] if hit else None, ranked, by_number=True)
    if not ranked:
        return Found(None, None, ranked)
    entry, score = ranked[0]
    return Found(entry if score >= threshold else None, score, ranked)


def is_stored_question(session: Session, question: str) -> bool:
    """Already complete, such as a suggestion that was clicked: nothing to rewrite."""
    ending = "?।.! "
    asked = question.lower().strip().rstrip(ending)
    matches = (func.rtrim(func.lower(c), ending) == asked for c in (Entry.question_en, Entry.question_hi))
    return session.scalar(select(Entry.id).where(Entry.active, or_(*matches)).limit(1)) is not None


def rewrite(llm: LLM, question: str, history: list[Message]) -> str:
    """The follow-up as a complete question, or unchanged."""
    try:
        lines = llm.complete(rewrite_messages(question, history)).splitlines()
    except LLMUnavailable as error:
        log.warning("Model unavailable for a follow-up: %s", error)
        return question
    return lines[0].strip().strip('"“”')[:1000] or question


def suggestion_for(found: Found, language: str, asked: list[str]) -> Entry | None:
    """The next closest entry that asks and answers something else."""
    skip_answers = {found.match.answer_en} if found.match else set()
    skip_questions = {q.casefold().strip() for q in asked}
    for entry, _ in found.ranked:
        question = (language == "hi" and entry.question_hi) or entry.question_en
        if entry.answer_en not in skip_answers and question.casefold().strip() not in skip_questions:
            return entry
    return None


def ask(
    session: Session,
    embedder: Embedder,
    llm: LLM | None,
    settings: Settings,
    question: str,
    language: str,
    input_mode: str = "typed",
    conversation_id: uuid.UUID | None = None,
    user_id: int | None = None,
) -> Reply:
    """`user_id` is who is asking: only they may continue their conversation."""
    started = time.perf_counter()
    history = []
    if conversation_id:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None or conversation.deleted_at or conversation.user_id != user_id:
            raise UnknownConversation
        history = list(session.scalars(
            select(Message).where(Message.conversation_id == conversation_id)
            .order_by(Message.id.desc()).limit(HISTORY_TURNS)
        ))[::-1]

    complete_already = bool(history) and is_stored_question(session, question)
    session.commit()  # do not hold a transaction open while the model works

    # Every other follow-up is completed first: on its own, "how do I do it?" matches some other pose
    searched = None
    if history and llm and not complete_already:
        complete = rewrite(llm, question, history)
        if complete.casefold() != question.casefold():
            searched = complete
    found = find(session, embedder, searched or question, settings.similarity_threshold)
    session.commit()

    entry, source = found.match, None
    answer, answer_source, model = NOTHING_FOUND[language], "none", None
    if entry:
        source = session.get(Source, entry.source_id)
        session.commit()
        answer, answer_source = (language == "hi" and entry.answer_hi) or entry.answer_en, "stored"
        if llm:
            book = "a general yoga collection" if source.code == "general" else source.name_en
            try:
                # A rewritten follow-up says what is meant; "the next one" alone does not
                written = llm.complete(answer_messages(entry, book, searched or question, language, history))
                # Links come only from the database
                if NOT_ANSWERED in written and not found.by_number:
                    entry, source, answer, answer_source = None, None, NOTHING_FOUND[language], "none"
                elif written := re.sub(r"\(?https?://\S+", "", written.replace(NOT_ANSWERED, "")).strip():
                    answer, answer_source, model = written, "model", llm.model
            except LLMUnavailable as error:
                log.warning("Model unavailable, returning the stored answer: %s", error)

    suggested = suggestion_for(found, language, [question, searched or ""])

    if conversation_id is None:
        conversation = Conversation(user_id=user_id)
        session.add(conversation)
        session.flush()
        conversation_id = conversation.id
    message = Message(
        conversation_id=conversation_id,
        language=language,
        input_mode=input_mode,
        question=question,
        search_question=searched,
        answer=answer,
        matched_entry_id=entry.id if entry else None,
        suggested_entry_id=suggested.id if suggested else None,
        score=found.score,
        answer_source=answer_source,
        model=model,
        response_ms=round((time.perf_counter() - started) * 1000),
    )
    session.add(message)
    session.commit()

    text = suggested and ((language == "hi" and suggested.question_hi) or suggested.question_en)
    return Reply(message, entry, source, text)
