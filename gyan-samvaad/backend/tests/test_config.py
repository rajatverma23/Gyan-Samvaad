import pytest
from pydantic import ValidationError

from app.config import ENV_FILE, Settings


def test_env_file_is_in_the_project_folder():
    assert ENV_FILE.parent.name == "gyan-samvaad"


def test_defaults(monkeypatch):
    for name in ("EMBED_MODEL", "LLM_MODEL", "LLM_BASE_URL", "SIMILARITY_THRESHOLD"):
        monkeypatch.delenv(name, raising=False)
    settings = Settings(_env_file=None, database_url="postgresql+psycopg://x@localhost/x")
    assert (settings.embed_model, settings.llm_model) == ("bharatgenai/Param2-Embedding-1.4B", "openai/gpt-oss-20b")
    assert settings.similarity_threshold == 0.72


def test_values_come_from_the_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("SIMILARITY_THRESHOLD", raising=False)
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=postgresql+psycopg://x@localhost/x\nSIMILARITY_THRESHOLD=0.8\nPOSTGRES_PASSWORD=x\n")
    assert Settings(_env_file=env).similarity_threshold == 0.8


def test_threshold_must_be_between_0_and_1():
    with pytest.raises(ValidationError):
        Settings(database_url="postgresql+psycopg://x@localhost/x", similarity_threshold=1.5)
