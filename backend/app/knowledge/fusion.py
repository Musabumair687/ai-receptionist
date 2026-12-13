from collections import defaultdict
from collections.abc import Iterable


def reciprocal_rank_fusion(
    *rankings: Iterable[str], rank_constant: int = 60, limit: int = 10,
) -> list[tuple[str, float]]:
    """Fuse already-authorized dense and lexical rankings by stable chunk ID."""
    if rank_constant < 1 or limit < 1:
        raise ValueError("Rank constant and limit must be positive")
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, chunk_id in enumerate(dict.fromkeys(ranking), start=1):
            scores[chunk_id] += 1 / (rank_constant + rank)
    return sorted(scores.items(), key=lambda result: (-result[1], result[0]))[:limit]
