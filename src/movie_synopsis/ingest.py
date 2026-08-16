"""Idempotent ingestion pipeline: load, normalize, chunk, embed, store."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from .chunkers import make_chunker
from .config import CorpusConfig
from .db import PgDb
from .embedders import make_embedder, vector_literal
from .loaders import load_records, normalize_record, source_hash
from .schema import FTS_INDEX_SQL, HNSW_INDEX_SQL


@dataclass
class IngestStats:
    documents_new: int = 0
    documents_updated: int = 0
    documents_skipped: int = 0
    chunks_inserted: int = 0


def _ensure_corpus(conn, config: CorpusConfig) -> str:
    config_json = json.dumps(
        {
            "loader": config.loader,
            "fields": config.fields,
            "chunker": config.chunker,
            "embedder": config.embedder,
            "language": config.language,
        }
    )
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM corpus WHERE name = %s", (config.name,))
        row = cur.fetchone()
        if row:
            cur.execute("UPDATE corpus SET config = %s WHERE id = %s", (config_json, row[0]))
            return row[0]
        cur.execute(
            "INSERT INTO corpus (name, config) VALUES (%s, %s) RETURNING id",
            (config.name, config_json),
        )
        return cur.fetchone()[0]


def _load_existing(conn, corpus_id: str) -> dict[str, tuple[str, str, str]]:
    """Map external_id -> (document_id, title, source_hash)."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT external_id, id, title, source_hash FROM documents WHERE corpus_id = %s",
            (corpus_id,),
        )
        return {row[0]: (row[1], row[2], row[3]) for row in cur.fetchall()}


def ingest_corpus(
    db: PgDb,
    config: CorpusConfig,
    embed_batch_size: int = 256,
    chunk_batch_size: int = 4096,
) -> IngestStats:
    """Load, chunk, embed, and store a corpus. Idempotent via source_hash."""
    stats = IngestStats()
    chunker = make_chunker(config.chunker)
    embedder = make_embedder(config.embedder)
    embedder_dim = embedder.dim
    if embedder_dim != 384:
        raise ValueError(
            f"Embedder dim {embedder_dim} != 384; schema currently fixed at vector(384)"
        )

    conn = db.connect()
    corpus_id = _ensure_corpus(conn, config)
    existing = _load_existing(conn, corpus_id)

    pending: list[tuple[str, int, str, dict, Any]] = []  # (doc_id, idx, text, meta, vec)
    pending_docs: dict[str, dict] = {}

    def flush_pending() -> None:
        nonlocal pending, pending_docs
        if not pending:
            return
        texts = [p[2] for p in pending]
        embeddings = embedder.embed(texts)
        with conn.cursor() as cur:
            for (doc_id, idx, text, meta, _), emb in zip(pending, embeddings, strict=True):
                cur.execute(
                    """
                    INSERT INTO chunks (document_id, chunk_index, content, metadata, embedding)
                    VALUES (%s, %s, %s, %s, %s::vector)
                    """,
                    (doc_id, idx, text, json.dumps(meta), vector_literal(emb)),
                )
        stats.chunks_inserted += len(pending)
        pending = []
        pending_docs = {}

    # Drop indexes during ingest for speed; recreated after.
    with conn.cursor() as cur:
        cur.execute("DROP INDEX IF EXISTS idx_chunks_embedding")
        cur.execute("DROP INDEX IF EXISTS idx_chunks_fts")

    processed = 0
    for record in load_records(config):
        norm = normalize_record(config, record)
        ext_id = norm["external_id"]
        if ext_id is None:
            continue
        h = source_hash(norm)
        prior = existing.get(ext_id)
        if prior and prior[2] == h:
            stats.documents_skipped += 1
            processed += 1
            continue

        with conn.cursor() as cur:
            if prior:
                cur.execute(
                    """
                    UPDATE documents
                    SET title = %s, content = %s, metadata = %s, source_hash = %s, updated_at = now()
                    WHERE id = %s RETURNING id
                    """,
                    (norm["title"], norm["content"], json.dumps(norm["metadata"]), h, prior[0]),
                )
                doc_id = prior[0]
                cur.execute("DELETE FROM chunks WHERE document_id = %s", (doc_id,))
                stats.documents_updated += 1
            else:
                cur.execute(
                    """
                    INSERT INTO documents (corpus_id, external_id, title, content, metadata, source_hash)
                    VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
                    """,
                    (
                        corpus_id,
                        ext_id,
                        norm["title"],
                        norm["content"],
                        json.dumps(norm["metadata"]),
                        h,
                    ),
                )
                doc_id = cur.fetchone()[0]
                stats.documents_new += 1

        chunks = chunker.chunk(norm["content"])
        for chunk in chunks:
            pending.append((doc_id, chunk.index, chunk.content, {}, None))
            pending_docs[doc_id] = doc_id
        if len(pending) >= chunk_batch_size:
            flush_pending()
        processed += 1

    flush_pending()

    with conn.cursor() as cur:
        cur.execute(FTS_INDEX_SQL)
        cur.execute(HNSW_INDEX_SQL)

    return stats
