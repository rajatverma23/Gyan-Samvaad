"""The app server's API. Only the app talks to it."""

import uuid
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, StringConstraints
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from gyan_app import accounts, feedback, history, speech
from gyan_app.auth import Throttle, Visitor, address, get_visitor, new_token
from gyan_app.chat import UnknownConversation, ask
from gyan_app.config import Settings, get_settings
from gyan_app.db import get_engine, get_session
from gyan_app.embeddings import Embedder, get_embedder
from gyan_app.llm import LLM
from gyan_app.models import User
from gyan_app.replies import ChatResponse, to_response


def get_llm() -> LLM | None:
    settings = get_settings()
    if not settings.llm_base_url:
        return None
    return LLM(settings.llm_base_url, settings.llm_model, settings.llm_timeout)


@asynccontextmanager
async def lifespan(app: FastAPI):
    get_embedder().embed_queries(["warm up"])  # load the model before the first question
    yield


app = FastAPI(title="Gyan Samvaad app server", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
# The app's screens run in a web view whose origin is the app's own. Tokens, not cookies, say who is
# asking, so another website cannot act for anyone: it has no token.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().app_origins.split(",") if o.strip()],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "X-Guest-Token", "Content-Type"],
    max_age=600,
)
app.include_router(accounts.router)
app.include_router(history.router)
app.include_router(feedback.router)
app.include_router(speech.router)


MAX_REQUEST_BYTES = 6_000_000  # a recording (speech.MAX_BYTES) and some room; questions are far smaller


class LimitBody:
    """Refuse a request body over MAX_REQUEST_BYTES, whether it says its length or not. There is no
    web server in front of the app server to do it."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        length = dict(scope["headers"]).get(b"content-length", b"0")
        if not length.isdigit() or int(length) > MAX_REQUEST_BYTES:
            return await too_large(send)
        seen = 0
        refused = False

        async def counted():
            nonlocal seen, refused
            if refused:
                return {"type": "http.disconnect"}
            message = await receive()
            seen += len(message.get("body", b""))
            if seen > MAX_REQUEST_BYTES:
                refused = True
                await too_large(send)
                return {"type": "http.disconnect"}  # the app stops reading, as if the client had left
            return message

        async def unless_refused(message):
            if not refused:
                await send(message)

        await self.app(scope, counted, unless_refused)


async def too_large(send):
    await send({"type": "http.response.start", "status": 413, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": b'{"detail":"The request is too large."}'})


app.add_middleware(LimitBody)  # added last, so it runs first


@app.middleware("http")
async def no_caching(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health")
def health():
    """200 when the server can use the database, 503 otherwise."""
    try:
        with get_engine().connect() as connection:
            pgvector = connection.scalar(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'"))
    except SQLAlchemyError:
        pgvector = None
    if pgvector is None:
        raise HTTPException(503, "The database cannot be used.")
    return {"status": "ok", "service": "gyan-samvaad-app"}


class ChatRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    language: Literal["en", "hi"]
    input_mode: Literal["typed", "voice"] = "typed"
    conversation_id: uuid.UUID | None = None  # empty starts a new conversation


class ChatReply(ChatResponse):
    guest_token: str | None = None  # set when this question made a new guest: keep it as X-Guest-Token


# Anyone can ask, and every question uses the models
questions = Throttle(seconds=60)


@app.post("/api/chat", response_model=ChatReply)
def chat(
    request: ChatRequest,
    http: Request,
    visitor: Visitor = Depends(get_visitor),
    session: Session = Depends(get_session),
    embedder: Embedder = Depends(get_embedder),
    llm: LLM | None = Depends(get_llm),
    settings: Settings = Depends(get_settings),
):
    questions.limit = settings.questions_per_minute
    if questions.blocked(address(http)):
        raise HTTPException(429, "Too many questions. Wait a minute.")
    questions.add(address(http))
    user, token = visitor.user, None
    if user is None:
        if request.conversation_id:  # a device with a conversation is known
            raise HTTPException(404, "Unknown conversation")
        user = User()  # a guest, from the first question on
        session.add(user)
        session.flush()
        token = new_token(session, user, settings)
        session.commit()
    try:
        reply = ask(session, embedder, llm, settings, request.question, request.language,
                    request.input_mode, request.conversation_id, user.id)
    except UnknownConversation:
        raise HTTPException(404, "Unknown conversation") from None
    return ChatReply(**to_response(reply, request.language).model_dump(), guest_token=token)
