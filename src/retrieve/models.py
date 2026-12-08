"""Embedding and reranking models (loaded once, on first use)."""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from src import config


@lru_cache(maxsize=1)
def _embedder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(config.EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def _reranker():
    from sentence_transformers import CrossEncoder
    local = config.MODELS_DIR / config.RERANKER_MODEL.split("/")[-1]
    return CrossEncoder(str(local) if (local / "model.safetensors").exists() else config.RERANKER_MODEL)


def embed_passages(texts: list[str], batch_size: int = 32) -> np.ndarray:
    """Unit-length embeddings for passages (no query instruction)."""
    return _embedder().encode(texts, batch_size=batch_size, normalize_embeddings=True,
                              show_progress_bar=len(texts) > 200)


def embed_query(question: str) -> np.ndarray:
    """Unit-length embedding for a search query (bge query instruction added)."""
    return _embedder().encode([config.EMBED_QUERY_PREFIX + question], normalize_embeddings=True)[0]


def rerank_scores(question: str, passages: list[str]) -> list[float]:
    """Cross-encoder relevance score per passage (higher = more relevant)."""
    if not passages:
        return []
    return [float(s) for s in _reranker().predict([(question, p) for p in passages])]
