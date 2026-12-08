-- RegTime schema (phase 1). Runs automatically when the Docker volume is first created;
-- src/ingest/load.py also applies it (every statement is idempotent).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    ref_no          text PRIMARY KEY,
    title           text NOT NULL,
    type            text NOT NULL CHECK (type IN ('direction', 'amendment', 'circular')),
    entity_type     text NOT NULL,
    issue_date      date NOT NULL,
    effective_date  date NOT NULL,
    early_adoption  boolean NOT NULL DEFAULT false,
    amends          text,
    source_url      text
);

-- One row per version of a clause. A version is in force on d when
-- valid_from <= d AND (valid_to IS NULL OR d < valid_to).
CREATE TABLE IF NOT EXISTS clauses (
    version_id  text PRIMARY KEY,               -- '<clause_id>@<valid_from>'
    clause_id   text NOT NULL,                  -- '<ref_no>:<para_no>'
    ref_no      text NOT NULL REFERENCES documents(ref_no),
    para_no     text NOT NULL,
    text        text NOT NULL,
    valid_from  date NOT NULL,
    valid_to    date,
    source_ref  text NOT NULL,                  -- document that produced this text
    chapter     text NOT NULL DEFAULT '',       -- e.g. 'XI'
    section     text NOT NULL DEFAULT '',       -- e.g. 'Q'
    embedding   vector(384),                    -- filled in phase 2 (bge-small)
    CHECK (valid_to IS NULL OR valid_to > valid_from)
);
-- For databases created before chapter/section existed.
ALTER TABLE clauses ADD COLUMN IF NOT EXISTS chapter text NOT NULL DEFAULT '';
ALTER TABLE clauses ADD COLUMN IF NOT EXISTS section text NOT NULL DEFAULT '';
-- Phase 2: keyword search and vector search.
ALTER TABLE clauses ADD COLUMN IF NOT EXISTS tsv tsvector
    GENERATED ALWAYS AS (to_tsvector('english', para_no || ' ' || text)) STORED;
CREATE INDEX IF NOT EXISTS clauses_tsv ON clauses USING gin (tsv);
-- No approximate vector index: a few thousand rows scan exactly in milliseconds, and an
-- approximate index plus a date filter can return fewer than k rows.

-- Embeddings keyed by a hash of the embedded text, so a rebuild or a new document
-- only embeds text that has not been seen before (incremental indexing).
CREATE TABLE IF NOT EXISTS embedding_cache (
    text_hash  text PRIMARY KEY,
    model      text NOT NULL,
    embedding  vector(384) NOT NULL
);

-- MuSiQue passages (public benchmark), kept apart from the RBI clauses.
CREATE TABLE IF NOT EXISTS passages (
    passage_id  text PRIMARY KEY,
    corpus      text NOT NULL,
    title       text NOT NULL,
    text        text NOT NULL,
    embedding   vector(384),
    tsv         tsvector GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || text)) STORED
);
CREATE INDEX IF NOT EXISTS passages_tsv ON passages USING gin (tsv);
CREATE INDEX IF NOT EXISTS clauses_clause_id ON clauses (clause_id);
CREATE INDEX IF NOT EXISTS clauses_dates ON clauses (valid_from, valid_to);

CREATE TABLE IF NOT EXISTS links (
    from_clause       text NOT NULL,            -- clause_id, or ref_no for amendment links
    to_clause_or_doc  text NOT NULL,            -- clause_id or ref_no
    type              text NOT NULL CHECK (type IN ('amends', 'deletes', 'inserts', 'defines', 'refers_to')),
    PRIMARY KEY (from_clause, to_clause_or_doc, type)
);
CREATE INDEX IF NOT EXISTS links_to ON links (to_clause_or_doc);
