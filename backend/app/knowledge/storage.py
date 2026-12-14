import hashlib
import json
import os
import pickle
from dataclasses import asdict
from pathlib import Path
from uuid import UUID, uuid4

from .bm25 import build_bm25, rank_bm25
from .fusion import reciprocal_rank_fusion
from .ingestion import Chunk


def _client(directory: Path):
    try:
        import chromadb
        from chromadb.config import Settings
    except ModuleNotFoundError as exc:
        if exc.name != "chromadb":
            raise
        raise ValueError("Install requirements-knowledge.txt to enable Chroma storage") from None
    return chromadb.PersistentClient(
        path=str(directory), settings=Settings(anonymized_telemetry=False)
    )


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data) -> None:
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False)
        file.flush()
        os.fsync(file.fileno())


class KnowledgeStorage:
    def __init__(self, root: Path, clinic_id: UUID, *, synthetic_demo: bool = False) -> None:
        self.clinic_id = clinic_id
        self.clinic_path = root / str(clinic_id)
        self.path = self.clinic_path / "synthetic-demo" if synthetic_demo else self.clinic_path
        self.policy = "synthetic-demo" if synthetic_demo else "strict"

    def _current(self) -> Path:
        try:
            generation = UUID((self.path / "current").read_text(encoding="ascii").strip())
        except FileNotFoundError:
            raise ValueError("No index has been published. Run --build first") from None
        return self.path / "generations" / str(generation)

    def fingerprint(self, chunks: list[Chunk], model: str, dimensions: int) -> str:
        ordered = sorted(chunks, key=lambda chunk: chunk.id)
        if self.policy == "strict":
            # Preserve compatibility with published generations that lack review metadata.
            fields = ("id", "source_id", "version", "text", "title", "heading")
            payload = [3, model, dimensions, [
                {field: getattr(chunk, field) for field in fields} for chunk in ordered
            ]]
        else:
            payload = [4, self.policy, model, dimensions, [asdict(chunk) for chunk in ordered]]
        return hashlib.sha256(json.dumps(payload).encode()).hexdigest()

    def matches(self, fingerprint: str) -> bool:
        if not (self.path / "current").exists():
            return False
        return _read(self._current() / "manifest.json")["fingerprint"] == fingerprint

    def active_fingerprint(self) -> str:
        return _read(self._current() / "manifest.json")["fingerprint"]

    def publish(
        self, chunks: list[Chunk], vectors: list[list[float]], *, model: str, dimensions: int
    ) -> None:
        if self.policy == "synthetic-demo" and any(
            not chunk.synthetic or chunk.approval_status != "approved" for chunk in chunks
        ):
            raise ValueError("The synthetic demo index requires approved synthetic chunks")
        if len({chunk.id for chunk in chunks}) != len(chunks) or len(chunks) != len(vectors):
            raise ValueError("Chunks must be unique and have one vector each")
        if any(len(vector) != dimensions for vector in vectors):
            raise ValueError("Vector dimensions do not match the generation")
        generation = str(uuid4())
        directory = self.path / "generations" / generation
        directory.mkdir(parents=True)
        collection = _client(directory / "chroma").create_collection(
            "chunks", embedding_function=None, configuration={"hnsw": {"space": "cosine"}}
        )
        for offset in range(0, len(chunks), 128):
            batch = chunks[offset:offset + 128]
            collection.add(
                ids=[chunk.id for chunk in batch],
                embeddings=vectors[offset:offset + len(batch)],
                metadatas=[
                    {
                        "source_id": chunk.source_id, "version": chunk.version,
                        "title": chunk.title, "heading": chunk.heading,
                        "clinic_id": str(self.clinic_id), "policy": self.policy,
                        "synthetic": chunk.synthetic,
                        "requires_practitioner_review": chunk.requires_practitioner_review,
                        "approval_status": chunk.approval_status,
                        "approved_by_role": chunk.approved_by_role,
                        "clinically_sensitive": chunk.clinically_sensitive,
                        "related_document_ids": json.dumps(chunk.related_document_ids),
                        "related_service_ids": json.dumps(chunk.related_service_ids),
                        "related_policy_ids": json.dumps(chunk.related_policy_ids),
                    }
                    for chunk in batch
                ],
            )
        if collection.count() != len(chunks):
            raise ValueError("Chroma did not persist the complete index")
        bm25 = build_bm25(chunks)
        _write(directory / "bm25.json", bm25)
        with (directory / "bm25.pkl").open("xb") as file:
            pickle.dump(bm25, file, protocol=pickle.HIGHEST_PROTOCOL)
            file.flush()
            os.fsync(file.fileno())
        expected_ids = {chunk.id for chunk in chunks}
        with (directory / "bm25.pkl").open("rb") as file:
            # This is the artifact just written above, never an uploaded pickle.
            pickle_ids = set(pickle.load(file)["lengths"])
        if (
            set(collection.get(include=[])["ids"]) != expected_ids
            or pickle_ids != expected_ids
            or set(_read(directory / "bm25.json")["lengths"]) != expected_ids
        ):
            raise ValueError("Chroma and BM25 chunk identities do not match the generation")
        _write(directory / "manifest.json", {
            "fingerprint": self.fingerprint(chunks, model, dimensions),
            "dimensions": dimensions,
            "clinic_id": str(self.clinic_id),
            "policy": self.policy,
            "chunks": {chunk.id: asdict(chunk) for chunk in chunks},
        })

        # Replace a single pointer only after both immutable artifacts are ready.
        pending = self.path / f".current-{generation}"
        with pending.open("x", encoding="ascii") as file:
            file.write(generation)
            file.flush()
            os.fsync(file.fileno())
        os.replace(pending, self.path / "current")

    def status(self) -> dict:
        directory = self._current()
        collection = _client(directory / "chroma").get_collection("chunks", embedding_function=None)
        manifest = _read(directory / "manifest.json")
        return {
            "generation": directory.name,
            "policy": self.policy,
            "chunks": len(manifest["chunks"]),
            "bm25_chunks": len(_read(directory / "bm25.json")["lengths"]),
            "chroma_vectors": collection.count(),
            "bm25_pickle": str(directory / "bm25.pkl") if (directory / "bm25.pkl").is_file() else None,
            "chroma_directory": str(directory / "chroma"),
        }

    def search(
        self, query: str, vector: list[float], *, fingerprint: str, limit: int = 10
    ) -> list[dict]:
        if not 1 <= limit <= 100:
            raise ValueError("Search limit must be between 1 and 100")
        directory = self._current()
        manifest = _read(directory / "manifest.json")
        if manifest["fingerprint"] != fingerprint:
            raise ValueError("Knowledge sources changed. Rebuild the index before searching")
        if len(vector) != manifest["dimensions"]:
            raise ValueError("Query vector dimensions do not match the index")
        chunks = manifest["chunks"]
        if not chunks:
            return []
        candidates = min(len(chunks), limit * 4)
        lexical = rank_bm25(_read(directory / "bm25.json"), query, candidates)
        collection = _client(directory / "chroma").get_collection("chunks", embedding_function=None)
        dense = collection.query(query_embeddings=[vector], n_results=candidates, include=[])["ids"][0]
        ranked = reciprocal_rank_fusion(
            (key for key in dense if key in chunks),
            (key for key in lexical if key in chunks),
            limit=limit,
        )
        return [{**chunks[key], "score": score} for key, score in ranked]
