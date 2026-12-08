"""Load documents, clause versions and links into PostgreSQL (full rebuild)."""

from __future__ import annotations

import psycopg

from src import config
from src.ingest.links import Link
from src.ingest.manifest import Document
from src.ingest.versions import ClauseVersion


def load_all(docs: list[Document], versions: list[ClauseVersion], links: list[Link],
             url: str = config.DATABASE_URL) -> None:
    """Replace the contents of all three tables in one transaction."""
    schema = (config.ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(schema)
        cur.execute("TRUNCATE links, clauses, documents")
        cur.executemany(
            "INSERT INTO documents (ref_no, title, type, entity_type, issue_date, effective_date,"
            " early_adoption, amends, source_url) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [(d.ref_no, d.title, d.type, d.entity_type, d.issue_date, d.effective_date,
              d.early_adoption, d.amends or None, d.source_url) for d in docs],
        )
        cur.executemany(
            "INSERT INTO clauses (version_id, clause_id, ref_no, para_no, text, valid_from,"
            " valid_to, source_ref, chapter, section) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [(v.version_id, v.clause_id, v.ref_no, v.para_no, v.text, v.valid_from,
              v.valid_to, v.source_ref, v.chapter, v.section) for v in versions],
        )
        cur.executemany(
            "INSERT INTO links (from_clause, to_clause_or_doc, type) VALUES (%s,%s,%s)"
            " ON CONFLICT DO NOTHING",
            [(l.from_clause, l.to_clause_or_doc, l.type) for l in links],
        )
        conn.commit()
    # Re-attach cached embeddings so a rebuild does not need re-embedding (phase 2).
    from src.retrieve.index import index_clauses
    index_clauses(url, embed_missing=False)
