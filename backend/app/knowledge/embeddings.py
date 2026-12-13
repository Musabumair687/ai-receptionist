import asyncio
import hashlib
import json
import math
import random
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

import httpx

Task = Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]


class EmbeddingError(RuntimeError):
    pass


class GeminiEmbeddings:
    def __init__(
        self, client: httpx.AsyncClient, api_key: str, *,
        timeout: float = 30, attempts: int = 4,
    ) -> None:
        if not api_key or timeout <= 0 or attempts < 1:
            raise ValueError("An API key, positive timeout and retry budget are required")
        self.client = client
        self._api_key = api_key
        self.timeout = timeout
        self.attempts = attempts
        self.model = "gemini-embedding-001"
        self.dimensions = 768

    async def embed(self, texts: list[str], task: Task) -> list[list[float]]:
        model = f"models/{self.model}"
        requests = [
            {
                "model": model,
                "content": {"parts": [{"text": text}]},
                "taskType": task,
                "outputDimensionality": self.dimensions,
            }
            for text in texts
        ]
        for attempt in range(self.attempts):
            hint = None
            try:
                async with asyncio.timeout(self.timeout):
                    response = await self.client.post(
                        f"https://generativelanguage.googleapis.com/v1beta/{model}:batchEmbedContents",
                        headers={"x-goog-api-key": self._api_key},
                        json={"requests": requests},
                    )
                if response.is_success:
                    try:
                        vectors = [item["values"] for item in response.json()["embeddings"]]
                        if len(vectors) != len(texts) or not all(
                            self.valid_vector(vector) for vector in vectors
                        ):
                            raise ValueError
                    except (KeyError, TypeError, ValueError):
                        raise EmbeddingError("Gemini returned invalid embedding vectors") from None
                    return vectors
                if response.status_code not in {408, 429, 500, 502, 503, 504}:
                    raise EmbeddingError(f"Gemini rejected the batch (HTTP {response.status_code})")
                hint = response.headers.get("Retry-After")
            except (TimeoutError, httpx.TransportError):
                pass

            if attempt + 1 == self.attempts:
                break
            delay = min(20, 2 ** attempt + random.random())
            if hint and re.fullmatch(r"[0-9]{1,5}", hint):
                if int(hint) > 60:
                    raise EmbeddingError("Gemini asked for a longer cooldown. Resume the job later")
                delay = max(delay, int(hint))
            await asyncio.sleep(delay)
        raise EmbeddingError("Gemini batch retry budget exhausted. Resume the job to continue")

    def valid_vector(self, vector: object) -> bool:
        return (
            isinstance(vector, list)
            and len(vector) == self.dimensions
            and all(type(value) in (int, float) and math.isfinite(value) for value in vector)
            and any(vector)
        )


class EmbeddingCheckpoint:
    """Local, installation-scoped cache. PostgreSQL remains authoritative for source metadata."""

    def __init__(self, path: Path) -> None:
        self.path = path

    async def embed(
        self, provider: GeminiEmbeddings, texts: list[str], *,
        task: Task = "RETRIEVAL_DOCUMENT", batch_size: int = 8,
    ) -> list[list[float]]:
        if not 1 <= batch_size <= 32:
            raise ValueError("Batch size must be between 1 and 32")
        if any(not text.strip() or len(text.encode("utf-8")) > 1800 for text in texts):
            raise ValueError("Embedding input must contain text and be at most 1800 UTF-8 bytes")
        keys = [
            hashlib.sha256(json.dumps(
                [provider.model, provider.dimensions, task, text], ensure_ascii=False
            ).encode("utf-8")).hexdigest()
            for text in texts
        ]
        unique = dict(zip(keys, texts))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path, timeout=0)) as db:
            try:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS embeddings (digest TEXT PRIMARY KEY, vector TEXT NOT NULL)"
                )
                vectors = {}
                pending_keys = list(unique)
                for start in range(0, len(pending_keys), batch_size):
                    batch = pending_keys[start:start + batch_size]
                    # Recheck under the write lock so two jobs never embed the same miss concurrently.
                    with db:
                        db.execute("BEGIN IMMEDIATE")
                        missing = []
                        for key in batch:
                            result = db.execute(
                                "SELECT vector FROM embeddings WHERE digest = ?", (key,)
                            ).fetchone()
                            if result:
                                vector = json.loads(result[0])
                                if not provider.valid_vector(vector):
                                    raise EmbeddingError("Invalid local embedding checkpoint")
                                vectors[key] = vector
                            else:
                                missing.append(key)
                        if missing:
                            fresh = await provider.embed([unique[key] for key in missing], task)
                            pairs = list(zip(missing, fresh, strict=True))
                            db.executemany(
                                "INSERT INTO embeddings (digest, vector) VALUES (?, ?)",
                                ((key, json.dumps(vector)) for key, vector in pairs),
                            )
                            vectors.update(pairs)
                return [vectors[key] for key in keys]
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
                    raise EmbeddingError("Another embedding job is using this checkpoint") from None
                raise
