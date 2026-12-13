import argparse
import asyncio
import json
from importlib.util import find_spec
from pathlib import Path
from uuid import UUID

import httpx

from app.core.config import Settings
from app.knowledge.embeddings import EmbeddingCheckpoint, EmbeddingError, GeminiEmbeddings
from app.knowledge.ingestion import Chunk, prepare_demo
from app.knowledge.storage import KnowledgeStorage

BACKEND = Path(__file__).resolve().parents[2]
CORPUS = BACKEND / "app/data/demo/aurelia_demo_dataset/aurelia_demo_dataset"
DEMO_CLINIC_ID = UUID("550e8400-e29b-41d4-a716-446655440000")


async def _operate(args, chunks: list[Chunk]) -> None:
    if (args.build or args.search is not None) and find_spec("chromadb") is None:
        raise ValueError("Install requirements-knowledge.txt before building or searching")
    secret = Settings().gemini_api_key
    if not secret:
        raise EmbeddingError("Set GEMINI_API_KEY in backend/.env first")
    storage = KnowledgeStorage(BACKEND / ".knowledge", args.clinic_id, synthetic_demo=args.synthetic_demo)
    checkpoint = EmbeddingCheckpoint(storage.clinic_path / "embeddings.sqlite3")
    async with httpx.AsyncClient(follow_redirects=False) as client:
        provider = GeminiEmbeddings(client, secret.get_secret_value(), timeout=args.timeout)
        fingerprint = storage.fingerprint(chunks, provider.model, provider.dimensions)
        if args.search is not None:
            if not storage.matches(fingerprint):
                raise ValueError("Run --build to publish the current sources before searching")
            [vector] = await provider.embed([args.search], "RETRIEVAL_QUERY")
            current_chunks, _ = prepare_demo(args.corpus, synthetic_demo=args.synthetic_demo)
            current = storage.fingerprint(current_chunks, provider.model, provider.dimensions)
            results = storage.search(args.search, vector, fingerprint=current)
            print(json.dumps(results, ensure_ascii=True))
            return
        if args.build and storage.matches(fingerprint):
            print("The published index is already current.")
            return
        vectors = await checkpoint.embed(provider, [chunk.text for chunk in chunks], batch_size=args.batch_size)
        if args.build:
            current_chunks, _ = prepare_demo(args.corpus, synthetic_demo=args.synthetic_demo)
            if storage.fingerprint(current_chunks, provider.model, provider.dimensions) != fingerprint:
                raise ValueError("Knowledge sources changed during the build. Run --build again")
            storage.publish(chunks, vectors, model=provider.model, dimensions=provider.dimensions)
            print(f"Published {len(chunks)} chunks to BM25 and Chroma.")
        else:
            print("Embedding checkpoint is ready.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare and search a local knowledge corpus.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--warm", action="store_true", help="Cache eligible document embeddings")
    mode.add_argument("--build", action="store_true", help="Publish persistent BM25 and Chroma indexes")
    mode.add_argument("--search", metavar="QUERY", help="Search the current published indexes")
    mode.add_argument("--status", action="store_true", help="Show published chunk and vector counts")
    parser.add_argument("--corpus", type=Path, default=CORPUS, help="Root of a trusted local corpus")
    parser.add_argument("--clinic-id", type=UUID, help="Installation clinic UUID")
    parser.add_argument("--synthetic-demo", action="store_true", help="Enable the isolated Aurelia demo corpus")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--batch-size", type=int, default=8)
    args = parser.parse_args()
    if args.synthetic_demo and args.clinic_id not in (None, DEMO_CLINIC_ID):
        parser.error("--synthetic-demo is reserved for the Aurelia demo clinic UUID")
    operate = args.warm or args.build or args.search is not None
    if (operate or args.status) and args.clinic_id is None:
        parser.error("--warm, --build, --search and --status require --clinic-id")
    if args.search is not None and (not args.search.strip() or len(args.search.encode("utf-8")) > 1800):
        parser.error("Search must contain text and be at most 1800 UTF-8 bytes")
    try:
        if args.status:
            storage = KnowledgeStorage(BACKEND / ".knowledge", args.clinic_id, synthetic_demo=args.synthetic_demo)
            print(json.dumps(storage.status(), indent=2))
            return
        chunks, held = prepare_demo(args.corpus, synthetic_demo=args.synthetic_demo)
        if args.search is None:
            print(f"Prepared {len(chunks)} chunks. Held documents: {', '.join(held) or 'none'}.")
        if operate:
            asyncio.run(_operate(args, chunks))
    except (EmbeddingError, ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Knowledge preparation stopped: {exc}\n")


if __name__ == "__main__":
    main()
