"""Settings of the app server, read from the environment and from app/.env."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ENV_FILE, extra="ignore")

    database_url: str

    hf_home: Path = Path.home() / ".cache" / "huggingface"
    embed_model: str = "bharatgenai/Param2-Embedding-1.4B"
    embed_device: str = "cpu"  # "cuda" to embed on a GPU
    embed_threads: int = Field(16, ge=1)  # CPU threads for embedding; the server may be shared
    llm_model: str = "openai/gpt-oss-20b"
    llm_base_url: str = ""  # empty: stored answers are returned without the model
    llm_timeout: float = 30  # seconds
    similarity_threshold: float = Field(0.72, ge=0, le=1)
    speech_url: str = ""  # the app's speech service; empty: no voice
    speech_timeout: float = 600  # seconds: reading a long answer takes minutes on a busy GPU

    session_days: int = Field(30, ge=1)  # how long a sign-in or guest lasts after its last use
    questions_per_minute: int = Field(30, ge=1)  # from one address
    # Web pages allowed to call the API: the app's own screens. Comma-separated.
    app_origins: str = "tauri://localhost,http://tauri.localhost,https://tauri.localhost"


@lru_cache
def get_settings() -> Settings:
    return Settings()
