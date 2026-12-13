from collections import Counter, defaultdict
from math import log1p
import re

from .ingestion import Chunk


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+(?:[-.]\w+)*", text.casefold())


def build_bm25(chunks: list[Chunk]) -> dict:
    lengths = {}
    postings = defaultdict(dict)
    for chunk in chunks:
        tokens = _tokens(chunk.text)
        lengths[chunk.id] = len(tokens)
        for term, count in Counter(tokens).items():
            postings[term][chunk.id] = count
    return {"lengths": lengths, "postings": dict(postings)}


def rank_bm25(index: dict, query: str, limit: int) -> list[str]:
    lengths, postings = index["lengths"], index["postings"]
    size = len(lengths)
    if not size:
        return []
    average = sum(lengths.values()) / size or 1
    scores = defaultdict(float)
    for term in dict.fromkeys(_tokens(query)):
        matches = postings.get(term, {})
        idf = log1p((size - len(matches) + 0.5) / (len(matches) + 0.5))
        for chunk_id, frequency in matches.items():
            length_factor = 0.25 + 0.75 * lengths[chunk_id] / average
            scores[chunk_id] += idf * frequency * 2.2 / (frequency + 1.2 * length_factor)
    return sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))[:limit]
