"""Search over clause versions (RBI, filtered by date) or MuSiQue passages.

Every RBI query only sees versions in force on the question date:
    valid_from <= d AND (valid_to IS NULL OR d < valid_to)
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from src import config

_STOP = set("""a an and are as at be by can did do does for from has have how in is it its may of on or
shall should that the their there these this to under was what when where which who whom why will with
would""".split())


@dataclass
class Hit:
    """One retrieved clause version or passage."""

    id: str               # citation id: clause_id ('<ref_no>:<para_no>') or passage_id
    text: str
    score: float = 0.0
    title: str = ""       # para_no for clauses, title for passages
    version_id: str = ""  # clauses only
    via: str = ""         # how it was found: vector / text / link:<type>
    meta: dict = field(default_factory=dict)

    def prompt_text(self) -> str:
        """Text shown to the language model and the reranker."""
        return self.text[:config.CLAUSE_CHARS]


def keyword_query(question: str) -> str:
    """OR-query of the question's content words for to_tsquery ('widget | limit | 5')."""
    words = [w for w in re.findall(r"[A-Za-z0-9]+", question) if w.lower() not in _STOP and len(w) > 1]
    return " | ".join(dict.fromkeys(words)) or "nothing"


class Store:
    """Search one corpus: 'rbi' (clauses) or a MuSiQue corpus name (passages)."""

    def __init__(self, corpus: str = "rbi", url: str = config.DATABASE_URL):
        self.corpus = corpus
        self.conn = psycopg.connect(url)
        register_vector(self.conn)

    def close(self) -> None:
        self.conn.close()

    # --- SQL pieces -------------------------------------------------------------
    def _base(self, as_of: date | None) -> tuple[str, str, list]:
        """(select list + from, where clause, params) for this corpus."""
        if self.corpus == "rbi":
            if as_of is None:
                raise ValueError("RBI questions need a date")
            return ("SELECT clause_id, text, para_no, version_id FROM clauses",
                    "valid_from <= %s AND (valid_to IS NULL OR %s < valid_to)", [as_of, as_of])
        return ("SELECT passage_id, text, title, '' FROM passages", "corpus = %s", [self.corpus])

    def _hits(self, rows, via: str) -> list[Hit]:
        return [Hit(r[0], r[1], float(r[4]) if len(r) > 4 else 0.0, r[2], r[3], via) for r in rows]

    # --- retrievers -------------------------------------------------------------
    def vector(self, qvec: np.ndarray, k: int, as_of: date | None = None) -> list[Hit]:
        """Nearest neighbours by cosine similarity."""
        select, where, params = self._base(as_of)
        sql = (f"{select.replace(' FROM', ', 1 - (embedding <=> %s) FROM', 1)} "
               f"WHERE embedding IS NOT NULL AND {where} ORDER BY embedding <=> %s LIMIT %s")
        rows = self.conn.execute(sql, [qvec, *params, qvec, k]).fetchall()
        return self._hits(rows, "vector")

    def text(self, question: str, k: int, as_of: date | None = None) -> list[Hit]:
        """PostgreSQL full-text search (OR of content words, ranked by ts_rank_cd)."""
        select, where, params = self._base(as_of)
        sql = (f"{select.replace(' FROM', ', ts_rank_cd(tsv, q) FROM', 1)}, to_tsquery('english', %s) q "
               f"WHERE tsv @@ q AND {where} ORDER BY 5 DESC LIMIT %s")
        rows = self.conn.execute(sql, [keyword_query(question), *params, k]).fetchall()
        return self._hits(rows, "text")

    def get(self, ids: list[str], as_of: date | None = None, via: str = "get") -> list[Hit]:
        """Fetch specific clauses / passages by citation id (in force on the date)."""
        if not ids:
            return []
        select, where, params = self._base(as_of)
        id_col = "clause_id" if self.corpus == "rbi" else "passage_id"
        rows = self.conn.execute(f"{select} WHERE {id_col} = ANY(%s) AND {where}", [ids, *params]).fetchall()
        return self._hits(rows, via)

    def linked(self, clause_ids: list[str], as_of: date) -> list[tuple[str, str, str]]:
        """Links touching these clauses: (from, to, type), both directions (RBI only)."""
        if self.corpus != "rbi" or not clause_ids:
            return []
        return self.conn.execute(
            "SELECT from_clause, to_clause_or_doc, type FROM links "
            "WHERE from_clause = ANY(%s) OR to_clause_or_doc = ANY(%s)", [clause_ids, clause_ids]).fetchall()

    def history(self, clause_id: str) -> list[dict]:
        """Every version of one clause, oldest first (RBI only)."""
        rows = self.conn.execute(
            "SELECT version_id, valid_from, valid_to, source_ref, para_no, chapter, section, text FROM clauses "
            "WHERE clause_id = %s ORDER BY valid_from", [clause_id]).fetchall()
        keys = ("version_id", "valid_from", "valid_to", "source_ref", "para_no", "chapter", "section", "text")
        return [dict(zip(keys, r)) for r in rows]

    def counts(self) -> dict[str, int]:
        """Row counts for the health check."""
        return {t: self.conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                for t in ("documents", "clauses", "links", "passages")}

    def in_force_versions(self, clause_ids: list[str], as_of: date) -> dict[str, str]:
        """clause_id -> version_id in force on the date (for the version check)."""
        rows = self.conn.execute(
            "SELECT clause_id, version_id FROM clauses WHERE clause_id = ANY(%s) "
            "AND valid_from <= %s AND (valid_to IS NULL OR %s < valid_to)", [clause_ids, as_of, as_of]).fetchall()
        return dict(rows)
