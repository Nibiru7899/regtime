"""CI retrieval check: load a tiny made-up corpus, run methods 1 and 2, require recall@3.

Run: python -m src.evaluate.retrieval_check
Needs the database and the embedding/reranker models; no language model.
Exits 1 if either method's recall@3 falls below the fixture's threshold.
"""

from __future__ import annotations

import json
import sys

import psycopg

from src import config
from src.retrieve.methods import dense, hybrid
from src.retrieve.store import Store

FIXTURE = config.ROOT / "tests" / "fixtures" / "retrieval_fixture.json"
CORPUS = "ci_fixture"


def load_fixture(url: str = config.DATABASE_URL) -> dict:
    """Insert the fixture passages and embed them."""
    fx = json.loads(FIXTURE.read_text(encoding="utf-8"))
    with psycopg.connect(url) as conn:
        conn.execute((config.ROOT / "sql" / "schema.sql").read_text(encoding="utf-8"))
        conn.execute("DELETE FROM passages WHERE corpus = %s", (CORPUS,))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO passages (passage_id, corpus, title, text) VALUES (%s, %s, %s, %s)",
                            [(p["id"], CORPUS, p["title"], p["text"]) for p in fx["passages"]])
    from src.retrieve.index import index_passages
    index_passages(url)
    return fx


def main(url: str = config.DATABASE_URL) -> int:
    """Load, search, print recall@3 per method, fail below the threshold."""
    fx = load_fixture(url)
    store = Store(CORPUS, url)
    ok = True
    try:
        for name, fn in (("vector", dense), ("hybrid+rerank", hybrid)):
            found = sum(set(q["relevant"]) <= {h.id for h in fn(store, q["question"], None, 3)}
                        for q in fx["questions"])
            recall = found / len(fx["questions"])
            ok &= recall >= fx["min_recall_at_3"]
            print(f"{name:14s} recall@3 = {recall:.2f} ({found}/{len(fx['questions'])})")
    finally:
        store.close()
    print("PASS" if ok else f"FAIL (need {fx['min_recall_at_3']})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
