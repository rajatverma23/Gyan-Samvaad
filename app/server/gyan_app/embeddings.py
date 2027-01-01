"""Turn questions into vectors with one of the embedding models.

The model is loaded on first use, so the API and the tests do not load PyTorch just by importing this.
"""

import hashlib
import math
import os
import threading
from dataclasses import dataclass
from functools import lru_cache

from gyan_app.config import get_settings


@dataclass(frozen=True)
class ModelSpec:
    revision: str | None = None
    trust_remote_code: bool = False  # runs Python from the model's repository: only with a revision that was read
    query_prompt: str | None = None  # name of the model's prompt for queries; documents never get one


SPECS = {
    "BAAI/bge-m3": ModelSpec(),
    "bharatgenai/Param2-Embedding-1.4B": ModelSpec(
        revision="96ba7c9b464f438c46392ec3b8e7c2610d0a18f9",
        trust_remote_code=True,
        query_prompt="query",
    ),
}


def load_model(name: str, spec: ModelSpec):
    settings = get_settings()
    # Read when huggingface_hub is first imported, so set it before that
    os.environ.setdefault("HF_HOME", str(settings.hf_home))

    import torch
    from sentence_transformers import SentenceTransformer

    device = settings.embed_device
    if device == "cpu":
        torch.set_num_threads(min(settings.embed_threads, os.cpu_count() or 1))
    return SentenceTransformer(
        name,
        device=device,
        cache_folder=str(settings.hf_home / "hub"),
        revision=spec.revision,
        trust_remote_code=spec.trust_remote_code,
        model_kwargs={"dtype": torch.float32} if device == "cpu" else {},
    )


class Embedder:
    def __init__(self, name: str, model=None):
        if name not in SPECS:
            raise ValueError(f"Unknown embedding model {name!r}. Add it to SPECS in gyan_app/embeddings.py.")
        self.name = name
        self.spec = SPECS[name]
        self._model = model
        self._lock = threading.Lock()  # one encode at a time: requests run in threads

    @property
    def model(self):
        if self._model is None:
            self._model = load_model(self.name, self.spec)
        return self._model

    def fingerprint(self, text: str) -> str:
        """Changes when the text or the model revision changes, so the vector must be made again."""
        return hashlib.sha256(f"{self.spec.revision or ''}\n{text}".encode()).hexdigest()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Vectors for stored questions."""
        return self._encode(texts, prompt_name=None)

    def embed_queries(self, texts: list[str]) -> list[list[float]]:
        """Vectors for what a user asks."""
        return self._encode(texts, prompt_name=self.spec.query_prompt)

    def _encode(self, texts: list[str], prompt_name: str | None) -> list[list[float]]:
        extra = {"prompt_name": prompt_name} if prompt_name else {}
        with self._lock:
            encoded = self.model.encode(texts, normalize_embeddings=True, **extra)
        vectors = [[float(x) for x in row] for row in encoded]
        if not all(math.isfinite(x) for row in vectors for x in row):
            raise ValueError(f"{self.name} returned a vector with invalid numbers")
        return vectors


@lru_cache
def get_embedder() -> Embedder:
    """The API's search model, loaded once."""
    return Embedder(get_settings().embed_model)
