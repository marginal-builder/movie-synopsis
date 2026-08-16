"""DDL for the engine's relational schema (corpus, documents, chunks) plus the evaluation tables."""

from __future__ import annotations

import psycopg

DEFAULT_LANGUAGE = "english"

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS corpus (
  id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name       TEXT NOT NULL UNIQUE,
  config     JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS documents (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  corpus_id   UUID NOT NULL REFERENCES corpus(id) ON DELETE CASCADE,
  external_id TEXT,
  title       TEXT NOT NULL,
  content     TEXT NOT NULL,
  metadata    JSONB NOT NULL DEFAULT '{}'::jsonb,
  source_hash TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (corpus_id, external_id)
);
CREATE INDEX IF NOT EXISTS idx_documents_corpus ON documents(corpus_id);

CREATE TABLE IF NOT EXISTS chunks (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index INT  NOT NULL,
  content     TEXT NOT NULL,
  metadata    JSONB NOT NULL DEFAULT '{}'::jsonb,
  embedding   vector(384),
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (document_id, chunk_index)
);
CREATE INDEX IF NOT EXISTS idx_chunks_document ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_chunks_fts ON chunks USING gin (to_tsvector('english', content));
"""

FTS_INDEX_SQL = "CREATE INDEX IF NOT EXISTS idx_chunks_fts ON chunks USING gin (to_tsvector('english', content));"
HNSW_INDEX_SQL = """
CREATE INDEX IF NOT EXISTS idx_chunks_embedding
  ON chunks USING hnsw (embedding vector_cosine_ops);
"""

EVAL_SQL = """
CREATE TABLE IF NOT EXISTS golden_sets (
  id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  corpus_id UUID NOT NULL REFERENCES corpus(id) ON DELETE CASCADE,
  name      TEXT NOT NULL,
  UNIQUE (corpus_id, name)
);
CREATE TABLE IF NOT EXISTS eval_cases (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  golden_set_id    UUID NOT NULL REFERENCES golden_sets(id) ON DELETE CASCADE,
  query            TEXT NOT NULL,
  relevant_doc_ids UUID[] NOT NULL
);
CREATE TABLE IF NOT EXISTS eval_runs (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  golden_set_id UUID NOT NULL REFERENCES golden_sets(id),
  retriever     TEXT NOT NULL,
  params        JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS eval_results (
  id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id    UUID NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
  case_id   UUID NOT NULL REFERENCES eval_cases(id),
  retrieved UUID[] NOT NULL,
  precision REAL NOT NULL,
  recall    REAL NOT NULL,
  f1        REAL NOT NULL,
  UNIQUE (run_id, case_id)
);
"""


def ensure_schema(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute(SCHEMA_SQL)
        cur.execute(EVAL_SQL)
