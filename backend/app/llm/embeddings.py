"""Embedding providers. All return unit-length vectors of EMBEDDING_DIM floats."""

import hashlib
import math
from functools import lru_cache
from typing import Literal, Protocol

from openai import AsyncOpenAI

from app.config import EMBEDDING_DIM, Settings, get_settings
from app.rag.text import tokenize

Task = Literal["document", "query"]

_PRESETS: dict[str, tuple[str, str]] = {
    # provider: (OpenAI-compatible base URL, default model)
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-embedding-001"),
    "openai": ("https://api.openai.com/v1", "text-embedding-3-small"),
}


class EmbeddingProvider(Protocol):
    model: str

    async def embed(self, texts: list[str], task: Task) -> list[list[float]]: ...


def _unit(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class OpenAICompatibleEmbeddings:
    """Works with any OpenAI-compatible /embeddings endpoint that supports `dimensions`."""

    def __init__(self, base_url: str, api_key: str, model: str, batch_size: int = 64) -> None:
        self.model = model
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key, max_retries=3, timeout=60)
        self._batch = batch_size

    async def embed(self, texts: list[str], task: Task) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self._batch):
            batch = texts[start : start + self._batch]
            response = await self._client.embeddings.create(
                model=self.model, input=batch, dimensions=EMBEDDING_DIM
            )
            # Gemini's compat API leaves `index` unset (returns input order); OpenAI sets it.
            data = response.data
            if len(data) != len(batch):
                raise RuntimeError(f"embeddings: expected {len(batch)} vectors, got {len(data)}")
            has_index = all(d.index is not None for d in data)
            ordered = sorted(data, key=lambda d: d.index) if has_index else data
            vectors.extend(_unit(list(d.embedding)) for d in ordered)
        return vectors


class FakeEmbeddings:
    """Deterministic hashed bag-of-words vectors: offline, free, and similar texts stay similar."""

    model = "fake-hash-bow"

    async def embed(self, texts: list[str], task: Task) -> list[list[float]]:
        return [self._one(t) for t in texts]

    @staticmethod
    def _one(text: str) -> list[float]:
        vec = [0.0] * EMBEDDING_DIM
        for token in tokenize(text):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "little") % EMBEDDING_DIM
            vec[index] += 1.0 if digest[4] & 1 else -1.0
        return _unit(vec)


def build_embeddings(settings: Settings) -> EmbeddingProvider:
    provider = settings.embeddings_provider
    if provider == "fake":
        return FakeEmbeddings()
    base_url, default_model = _PRESETS[provider]
    api_key = settings.gemini_api_key if provider == "gemini" else settings.openai_api_key
    if not api_key:
        raise RuntimeError(
            f"{provider.upper()}_API_KEY is not set "
            "(or set EMBEDDINGS_PROVIDER=fake for offline dev)"
        )
    return OpenAICompatibleEmbeddings(base_url, api_key, settings.embeddings_model or default_model)


@lru_cache
def get_embeddings() -> EmbeddingProvider:
    return build_embeddings(get_settings())
