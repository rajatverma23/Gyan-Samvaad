"""The website's API."""

import uuid
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.chat import Reply, UnknownConversation, ask
from app.config import Settings, get_settings
from app.db import get_engine, get_session
from app.embeddings import Embedder
from app.llm import LLM

WEB_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "dist"  # made by "npm run build"


@lru_cache
def get_embedder() -> Embedder:
    return Embedder(get_settings().embed_model)


def get_llm() -> LLM | None:
    settings = get_settings()
    if not settings.llm_base_url:
        return None
    return LLM(settings.llm_base_url, settings.llm_model, settings.llm_timeout)


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_embedder().embed_queries(["warm up"])  # load the model before the first question
    yield


app = FastAPI(title="Gyan Samvaad", lifespan=lifespan)


@app.get("/api/health")
def health(response: Response):
    """200 when the API can use the database, 503 with the reason otherwise."""
    database, pgvector = "ok", None
    try:
        with get_engine().connect() as connection:
            pgvector = connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
    except SQLAlchemyError:
        database = "unreachable"

    healthy = pgvector is not None  # missing until the migrations have run
    if not healthy:
        response.status_code = 503
    return {"status": "ok" if healthy else "error", "database": database, "pgvector": pgvector}


class ChatRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    language: Literal["en", "hi"]
    input_mode: Literal["typed", "voice"] = "typed"
    conversation_id: uuid.UUID | None = None  # empty starts a new conversation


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


@app.post("/api/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    session: Session = Depends(get_session),
    embedder: Embedder = Depends(get_embedder),
    llm: LLM | None = Depends(get_llm),
    settings: Settings = Depends(get_settings),
):
    try:
        reply = ask(session, embedder, llm, settings, request.question, request.language,
                    request.input_mode, request.conversation_id)
    except UnknownConversation:
        raise HTTPException(404, "Unknown conversation") from None
    return to_response(reply, request.language)


def serve_web_page(api: FastAPI, folder: Path) -> None:
    """Serve the built page from the same address as the API, if it has been built."""
    if folder.is_dir():
        api.mount("/", StaticFiles(directory=folder, html=True), name="web")


serve_web_page(app, WEB_PAGE)  # last: it takes every path the routes above do not
