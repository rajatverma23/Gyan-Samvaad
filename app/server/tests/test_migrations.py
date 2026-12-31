from alembic import command
from sqlalchemy import text

from gyan_app.db import get_engine


def has_vector() -> bool:
    with get_engine().connect() as connection:
        return connection.scalar(text("SELECT count(*) FROM pg_extension WHERE extname = 'vector'")) == 1


def test_up_down_and_up_again(migrations):
    assert not has_vector()
    command.upgrade(migrations, "head")
    assert has_vector()
    command.downgrade(migrations, "base")
    assert not has_vector()
    command.upgrade(migrations, "head")
    assert has_vector()
