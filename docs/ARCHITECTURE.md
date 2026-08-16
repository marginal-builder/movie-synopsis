# Architecture

This document explains how Movie Synopsis works: why PGlite runs in a Node
sidecar, how ingestion and retrieval are wired together, and how the pieces fit.

## System overview

```
┌───────────────────────────────────────────────────────────────┐
│  Python (movie_synopsis package)                              │
│                                                               │
│  cli.py ── ingest / search / ask / eval / serve               │
│  api.py ── FastAPI (HTTP, serves the built frontend)          │
│                                                               │
│  CorpusStore ── search facade                                 │
│     ├── VectorRetriever   (pgvector, cosine)                  │
│     ├── FtsRetriever      (tsvector, AND/OR)                  │
│     └── HybridRetriever   (weighted RRF fusion)               │
│     └── rerankers (LLM individual/batch, cross-encoder)       │
│  evaluator.py ── golden-set harness                           │
│  generation.py ── grounded-answer LLM prompts                 │
│  llm.py ── multi-provider failover client                     │
│                                                               │
│  db.py ── one shared psycopg connection                       │
└──────────────────────────┬────────────────────────────────────┘
                           │ PostgreSQL wire protocol (Unix socket)
┌──────────────────────────┴────────────────────────────────────┐
│  Node sidecar (sidecar/server.mjs)                            │
│  PGLiteSocketServer → PGlite → Postgres 18 + pgvector         │
│  data dir: data/db (persisted on disk)                        │
└───────────────────────────────────────────────────────────────┘
```

## Why a Node sidecar

PGlite is Postgres compiled to WebAssembly. It ships for Node.js but has no
official Python binding, so we run it as a tiny sidecar process that listens on
a Unix socket using the standard PostgreSQL wire protocol (`pglite-socket`).
Python connects to it with a plain `psycopg` driver — the same driver you would
use against any Postgres.

Consequences:

- **Node >= 20 is required at runtime.** The sidecar is a single, dependency-light
  file; PGlite itself is the actively maintained upstream.
- **One shared connection, not a pool.** PGlite multiplexes all clients over a
  single connection; holding one psycopg connection avoids multiplexer edge cases.
- **Unix socket only.** There is no TLS and the engine is meant to stay local.
- **Stale socket files must be unlinked** before restart (`EADDRINUSE`); the
  Python driver owns socket cleanup.

Alternatives were evaluated (pglite WASI bindings, embedded Postgres binaries,
`embedded-postgres` wrappers); the sidecar was chosen because it is the only
path with pgvector support that does not drag in a single-vendor native download.

## Schema

`src/movie_synopsis/schema.py` defines four domain tables and four evaluation tables:

- `corpus` — one row per named corpus; stores the `CorpusConfig` as JSONB.
- `documents` — one row per logical document (`title`, `content`, `metadata`,
  `external_id` for idempotent upserts).
- `chunks` — the searchable unit. Each chunk holds a pgvector `vector(384)`
  embedding and a `tsvector` GIN index is built on its content.
- `golden_sets` / `eval_cases` / `eval_runs` / `eval_results` — evaluation harness
  state: title-keyed test cases, persisted runs, and per-case precision/recall/F1.

## Ingestion

`ingest_corpus` is idempotent by content hash:

1. Load raw records (`loaders`: json / jsonl / csv) and normalize them into
   `external_id`, `title`, `content`, `metadata` (`loaders.normalize_record`).
2. Chunk the content (`chunkers`: fixed-size, semantic/sentence, token).
3. Embed each chunk with the corpus-configured embedder.
4. Upsert documents (skipping unchanged ones via `source_hash`) and rebuild the
   GIN/HNSW indexes after the batch insert pass.

## Retrieval

Three retrievers produce a ranked list of documents per query:

| Retriever | Mechanism | Strengths |
|---|---|---|
| `VectorRetriever` | Cosine similarity over chunk embeddings (`<=>`), max over chunks | Semantic matches, paraphrases, no shared terms |
| `FtsRetriever` (AND) | `websearch_to_tsquery` (all terms, phrase support) | Precision; exact phrases |
| `FtsRetriever` (OR) | `to_tsquery` union; ranked by matched-term count | Recall for long-tail queries whose terms are spread across chunks |

`HybridRetriever` merges the three with **weighted Reciprocal Rank Fusion**:

```python
RRF_K = 60          # RRF smoothing constant
DEFAULT_WEIGHTS = {"vector": 4.0, "and": 1.0, "or": 1.0}
```

The FTS-OR list is ordered by `nmatched` (how many of the query's lexemes appear
in the document) rather than raw `ts_rank_cd`, because rank alone produces huge
tie groups that make ordering — and therefore RRF — unstable. A deterministic
title tiebreak keeps results reproducible.

### Why the weights are what they are

The default weights were chosen empirically against `data/golden_dataset.json`
(see `docs/EVALUATION.md`), not by hand-waving: hybrid reaches 10/10 case recall
with MRR 8.83, beating vector-only (9/10, MRR 8.00) and FTS-only (5/10, MRR 3.33).
The same golden set is locked into `tests/test_retrieval.py`.

## Generation

`generation.answer` builds a grounded prompt from the retrieved documents
(`best_chunk` of each result) and sends it through `llm.complete`, which tries
providers in order (Gemini → Groq → OpenRouter) and falls back across models,
only raising once every provider has failed.

## API & CLI

- `api.py` — FastAPI app: `/api/search`, `/api/ask`, corpus browsing, and the
  eval endpoints. Serves `frontend/dist` when it has been built, so a single
  `movie-synopsis serve` process runs the whole application.
- `cli.py` — `movie-synopsis` console script mirroring the API for scripts.
