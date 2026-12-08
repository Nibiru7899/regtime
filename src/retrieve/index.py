"""Fill embeddings for clauses and passages, reusing cached ones (incremental indexing).

Run: python -m src.retrieve.index

Each text is hashed together with the model name. A hash already in
embedding_cache is reused, so after adding one new document only its new or
changed clauses are embedded.
"""

from __future__ import annotations

import hashlib
import logging
import sys

import psycopg
from pgvector.psycopg import register_vector

from src import config

log = logging.getLogger("regtime.index")

TABLES = {  # table -> (id column, SQL expression for the text that is embedded)
    "clauses": ("version_id", "para_no || ': ' || text"),
    "passages": ("passage_id", "title || ': ' || text"),
}


def _hash(text: str) -> str:
    return hashlib.sha256(f"{config.EMBEDDING_MODEL}\n{text}".encode()).hexdigest()


def _index(conn: psycopg.Connection, table: str, embed_missing: bool) -> tuple[int, int]:
    id_col, text_expr = TABLES[table]
    rows = conn.execute(f"SELECT {id_col}, {text_expr} FROM {table} WHERE embedding IS NULL").fetchall()
    if not rows:
        return 0, 0
    hashes = {rid: _hash(text) for rid, text in rows}
    cached = dict(conn.execute("SELECT text_hash, embedding FROM embedding_cache WHERE text_hash = ANY(%s)",
                               (list(set(hashes.values())),)).fetchall())
    from_cache = [(cached[h], rid) for rid, h in hashes.items() if h in cached]
    with conn.cursor() as cur:
        cur.executemany(f"UPDATE {table} SET embedding = %s WHERE {id_col} = %s", from_cache)
    todo = [(rid, text) for rid, text in rows if hashes[rid] not in cached]
    if todo and embed_missing:
        from src.retrieve.models import embed_passages
        vectors = embed_passages([text for _, text in todo])
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO embedding_cache (text_hash, model, embedding) VALUES (%s, %s, %s)"
                            " ON CONFLICT DO NOTHING",
                            [(hashes[rid], config.EMBEDDING_MODEL, v) for (rid, _), v in zip(todo, vectors)])
            cur.executemany(f"UPDATE {table} SET embedding = %s WHERE {id_col} = %s",
                            [(v, rid) for (rid, _), v in zip(todo, vectors)])
    conn.commit()
    return len(from_cache), len(todo) if embed_missing else 0


def index_clauses(url: str = config.DATABASE_URL, embed_missing: bool = True) -> tuple[int, int]:
    """Embed clause versions that have no embedding. Returns (from cache, newly embedded)."""
    with psycopg.connect(url) as conn:
        register_vector(conn)
        return _index(conn, "clauses", embed_missing)


def index_passages(url: str = config.DATABASE_URL) -> tuple[int, int]:
    """Embed MuSiQue passages that have no embedding."""
    with psycopg.connect(url) as conn:
        register_vector(conn)
        return _index(conn, "passages", True)


def main() -> int:
    """CLI entry point."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cached, new = index_clauses()
    log.info("clauses: %d embeddings from cache, %d newly embedded", cached, new)
    cached, new = index_passages()
    log.info("passages: %d embeddings from cache, %d newly embedded", cached, new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
