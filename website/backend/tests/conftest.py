"""Tests use their own database, <name>_test, never the real one."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app import importer
from app.auth import throttle
from app.config import Settings, get_settings
from app.db import get_engine
from app.embeddings import Embedder
from app.main import app, get_embedder, questions
from fakes import MODEL, FakeModel, FakeServer

BACKEND = Path(__file__).resolve().parents[1]

real_url = make_url(Settings().database_url)
test_url = real_url.set(database=f"{real_url.database}_test")


@pytest.fixture(scope="session")
def database_url():
    """Create the test database if it is missing."""
    admin = create_engine(real_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        exists = connection.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": test_url.database})
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    admin.dispose()
    return test_url.render_as_string(hide_password=False)


def clear_caches():
    if get_engine.cache_info().currsize:
        get_engine().dispose()
    get_engine.cache_clear()
    get_settings.cache_clear()


@pytest.fixture
def use_database(monkeypatch):
    """Point the app at a database for one test."""

    def use(url):
        monkeypatch.setitem(os.environ, "DATABASE_URL", url)
        clear_caches()

    yield use
    monkeypatch.undo()
    clear_caches()


@pytest.fixture
def migrations(database_url, use_database):
    """Alembic on an empty test database."""
    use_database(database_url)
    config = Config(BACKEND / "alembic.ini")
    command.downgrade(config, "base")
    yield config
    command.downgrade(config, "base")


@pytest.fixture
def server():
    fake = FakeServer()
    yield fake
    fake.server.shutdown()
    fake.server.server_close()


@pytest.fixture
def embedder():
    return Embedder(MODEL, model=FakeModel())


@pytest.fixture
def client(migrations, embedder, server, monkeypatch, tmp_path):
    command.upgrade(migrations, "head")
    monkeypatch.setenv("LLM_BASE_URL", server.url)
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-20b")
    monkeypatch.setenv("SIMILARITY_THRESHOLD", "0.72")
    monkeypatch.setenv("QUESTIONS_PER_MINUTE", "30")
    monkeypatch.setenv("SPEECH_URL", "")  # off unless a test turns it on, whatever .env says
    get_settings.cache_clear()
    corrections = tmp_path / "fixes.csv"
    link = "https://gyanbharatam.com/manuscript/view?id=9f06fbc7-3682-4966-8d7c-8fb86aaa0275"
    corrections.write_text(
        "id,corrected_link,corrected_page,corrected_shloka\n" + "".join(f"{i},{link},,\n" for i in range(1, 134)),
        encoding="utf-8",
    )
    with Session(get_engine()) as session:
        importer.run(session, [embedder], corrections=corrections)
    app.dependency_overrides[get_embedder] = lambda: embedder
    throttle.clear()
    questions.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()
