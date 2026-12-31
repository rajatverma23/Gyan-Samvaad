from alembic import command
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_ok_after_migrations(migrations):
    command.upgrade(migrations, "head")
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"
    assert response.json()["pgvector"]


def test_reports_missing_migrations(migrations):
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "ok", "pgvector": None}


def test_reports_unreachable_database(use_database):
    use_database("postgresql+psycopg://gyan:x@127.0.0.1:1/gyan")
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unreachable", "pgvector": None}
