from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Any

import numpy as np

from shared.core.config import Settings, get_settings
from shared.core.logging import get_logger

logger = get_logger("ai.embeddings")


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b:
        return 0.0
    try:
        va = np.asarray(a, dtype=float)
        vb = np.asarray(b, dtype=float)
    except (TypeError, ValueError):
        return 0.0
    if len(va) != len(vb) or np.linalg.norm(va) == 0 or np.linalg.norm(vb) == 0:
        return 0.0
    return float(np.dot(va, vb) / (np.linalg.norm(va) * np.linalg.norm(vb)))


class EmbeddingProvider:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.provider = settings.embedding_provider
        self.model_name = (
            settings.openai_embedding_model
            if self.provider == "openai"
            else settings.embedding_model
        )
        self._local = None
        self._openai = None

    def _local_model(self):
        if self._local is None:
            try:
                from sentence_transformers import SentenceTransformer

                self._local = SentenceTransformer(self.settings.embedding_model)
            except ImportError as exc:
                raise RuntimeError(
                    "sentence-transformers not installed (pip install jobintel-shared[ai])"
                ) from exc
        return self._local

    def _openai_client(self):
        if self._openai is None:
            from openai import AsyncOpenAI

            self._openai = AsyncOpenAI(api_key=self.settings.openai_api_key)
        return self._openai

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.provider == "openai":
            if not self.settings.openai_api_key:
                raise RuntimeError("OPENAI_API_KEY not configured for embeddings")
            response = await self._openai_client().embeddings.create(
                model=self.settings.openai_embedding_model, input=texts
            )
            return [item.embedding for item in response.data]
        loop = asyncio.get_running_loop()
        model = self._local_model()
        vectors = await loop.run_in_executor(None, model.encode, texts)
        return [v.tolist() for v in vectors]

    async def embed_one(self, text: str) -> list[float]:
        if not text.strip():
            text = "job"
        return (await self.embed([text]))[0]


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    return EmbeddingProvider(get_settings())


class VectorStore:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._client = None

    def _store(self):
        if self._client is None:
            try:
                from qdrant_client import AsyncQdrantClient

                self._client = AsyncQdrantClient(url=self.settings.qdrant_url)
            except ImportError as exc:
                raise RuntimeError(
                    "qdrant-client not installed (pip install jobintel-shared[ai])"
                ) from exc
        return self._client

    async def ensure_collection(self, size: int) -> None:
        client = self._store()
        try:
            await client.create_collection(
                collection_name=self.settings.qdrant_collection,
                vectors_config={"size": size, "distance": "Cosine"},
            )
        except Exception:
            pass

    async def upsert_job(self, job_id: int, vector: list[float], payload: dict[str, Any]) -> None:
        client = self._store()
        await client.upsert(
            collection_name=self.settings.qdrant_collection,
            points=[{"id": job_id, "vector": vector, "payload": payload}],
        )

    async def search(
        self, vector: list[float], top_k: int = 5, score_threshold: float = 0.0
    ) -> list[tuple[int, float, dict[str, Any]]]:
        client = self._store()
        result = await client.search(
            collection_name=self.settings.qdrant_collection,
            query_vector=vector,
            limit=top_k,
            score_threshold=score_threshold,
        )
        return [(point.id, point.score, point.payload or {}) for point in result]

    async def load_vector(self, job_id: int) -> list[float] | None:
        client = self._store()
        try:
            point = await client.retrieve(
                collection_name=self.settings.qdrant_collection, ids=[job_id], with_vectors=True
            )
        except Exception:
            return None
        if point and point[0].vector:
            return point[0].vector
        return None

    async def ping(self) -> bool:
        return True

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
