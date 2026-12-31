"""The website's API."""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import accounts, admin, export, feedback, history, speech
from app.auth import GUEST_COOKIE, Throttle, Visitor, get_visitor, start_session
from app.chat import UnknownConversation, ask
from app.config import Settings, get_settings
from app.db import get_engine, get_session
from app.embeddings import Embedder, get_embedder
from app.llm import LLM
from app.models import User
from app.replies import ChatResponse, to_response

WEB_PAGE = Path(__file__).resolve().parents[2] / "frontend" / "dist"  # made by "npm run build"


def get_llm() -> LLM | None:
    settings = get_settings()
    if not settings.llm_base_url:
        return None
    return LLM(settings.llm_base_url, settings.llm_model, settings.llm_timeout)


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_embedder().embed_queries(["warm up"])  # load the model before the first question
    yield


# No API documentation pages: they are for developers, and load scripts from another site
app = FastAPI(title="Gyan Samvaad", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(accounts.router)
app.include_router(history.router)
app.include_router(feedback.router)
app.include_router(admin.router)
app.include_router(export.router)
app.include_router(speech.router)


@app.middleware("http")
async def protect_api(request: Request, call_next):
    """Refuse changes asked for by other websites, and keep answers out of caches."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin is not None:
        if urlsplit(origin).netloc != request.headers.get("host"):
            return JSONResponse({"detail": "Cross-site request refused"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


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


# Anyone can ask, and every question uses the models
questions = Throttle(seconds=60)


@app.post("/api/chat", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    http: Request,
    response: Response,
    visitor: Visitor = Depends(get_visitor),
    session: Session = Depends(get_session),
    embedder: Embedder = Depends(get_embedder),
    llm: LLM | None = Depends(get_llm),
    settings: Settings = Depends(get_settings),
):
    address = (http.client.host if http.client else "",)
    questions.limit = settings.questions_per_minute
    if questions.blocked(address):
        raise HTTPException(429, "Too many questions. Wait a minute.")
    questions.add(address)
    user = visitor.user
    if user is None:
        if request.conversation_id:  # nobody's browser has a conversation without being known
            raise HTTPException(404, "Unknown conversation")
        user = User()  # a guest, from the first question on
        session.add(user)
        session.flush()
        start_session(session, user, http, response, GUEST_COOKIE, settings)
        session.commit()
    try:
        reply = ask(session, embedder, llm, settings, request.question, request.language,
                    request.input_mode, request.conversation_id, user.id)
    except UnknownConversation:
        raise HTTPException(404, "Unknown conversation") from None
    return to_response(reply, request.language)


def serve_web_page(api: FastAPI, folder: Path) -> None:
    """Serve the built page from the same address as the API, if it has been built."""
    if folder.is_dir():
        api.mount("/", StaticFiles(directory=folder, html=True), name="web")


serve_web_page(app, WEB_PAGE)  # last: it takes every path the routes above do not
