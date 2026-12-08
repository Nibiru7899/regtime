"""Retrieval methods 1 and 2.

    1  single vector search
    2  hybrid: vector + full-text, fused with reciprocal rank fusion, then reranked
       by a cross-encoder
"""

from __future__ import annotations

from datetime import date

from src import config
from src.retrieve.store import Hit, Store


def rrf(rankings: list[list[Hit]], k: int = config.RRF_K) -> list[Hit]:
    """Reciprocal rank fusion: score(id) = sum over lists of 1 / (k + rank)."""
    scores: dict[str, float] = {}
    first: dict[str, Hit] = {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, start=1):
            scores[hit.id] = scores.get(hit.id, 0.0) + 1.0 / (k + rank)
            first.setdefault(hit.id, hit)
    fused = sorted(first.values(), key=lambda h: -scores[h.id])
    for h in fused:
        h.score = scores[h.id]
    return fused


def dense(store: Store, question: str, as_of: date | None, k: int = config.TOP_K) -> list[Hit]:
    """Method 1: top-k by embedding similarity."""
    from src.retrieve.models import embed_query
    return store.vector(embed_query(question), k, as_of)


def hybrid(store: Store, question: str, as_of: date | None, k: int = config.TOP_K) -> list[Hit]:
    """Method 2: vector + keyword candidates, RRF, cross-encoder rerank, top-k."""
    from src.retrieve.models import embed_query, rerank_scores
    vec = store.vector(embed_query(question), config.CANDIDATES, as_of)
    kw = store.text(question, config.CANDIDATES, as_of)
    pool = rrf([vec, kw])[:config.RERANK_POOL]
    scores = rerank_scores(question, [f"{h.title}: {h.prompt_text()}" for h in pool])
    for h, s in zip(pool, scores):
        h.score = s
    return sorted(pool, key=lambda h: -h.score)[:k]
