# Changelog

All notable changes to this project are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- PGlite-backed RAG engine:
  - Schema-agnostic ingestion (json / jsonl / csv loaders, fixed / semantic / token chunkers).
  - Retrievers: pgvector cosine, tsvector full-text (AND/OR), and 3-way weighted RRF hybrid.
  - LLM generation with a single grounded-answer prompt (citations `[n]`).
  - LLM and cross-encoder rerankers.
  - Golden-set evaluation harness with persisted runs.
- FastAPI application with typed request/response models and a bundled static frontend.
- Command-line interface (`movie-synopsis`): db-init, ingest, search, ask, eval-import, eval, serve.
- React + Tailwind web UI (search, answers, document detail, evaluation).
- Golden-set regression tests plus self-contained pipeline smoke tests.
