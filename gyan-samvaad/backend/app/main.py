"""The website's API."""

from fastapi import FastAPI, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.db import get_engine

app = FastAPI(title="Gyan Samvaad")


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
