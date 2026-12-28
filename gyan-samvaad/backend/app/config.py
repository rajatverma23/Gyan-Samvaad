"""Settings, read from the environment and from gyan-samvaad/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str

    hf_home: Path = Path.home() / ".cache" / "huggingface"
    embed_model: str = "BAAI/bge-m3"
    embed_device: str = "cpu"  # "cuda" to embed on a GPU
    llm_model: str = "openai/gpt-oss-20b"
    llm_base_url: str = ""  # empty until a model server is available
    similarity_threshold: float = Field(0.72, ge=0, le=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
