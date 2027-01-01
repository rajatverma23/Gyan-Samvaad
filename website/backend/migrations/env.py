"""Run migrations against the database named in the settings."""

from alembic import context
from sqlalchemy import create_engine

from app import models  # noqa: F401  (registers the tables on Base)
from app.config import get_settings
from app.db import Base

engine = create_engine(get_settings().database_url)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()

engine.dispose()
