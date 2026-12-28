"""Tests use their own database, <name>_test, never the real one."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, make_url, text

from app.config import Settings, get_settings
from app.db import get_engine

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
