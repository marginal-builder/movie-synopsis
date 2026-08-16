# Contributing

Thanks for considering a contribution to Movie Synopsis. This document covers
how to set up a development environment, run checks, and open a pull request.

## Development setup

Prerequisites: Python 3.10+, Node 20+, and [uv](https://docs.astral.sh/uv/).

```sh
# Python package + dev tools (pytest, ruff)
uv sync --extra dev

# Node sidecar (PGlite)
cd sidecar && npm install

# Frontend (optional, only for UI work)
cd frontend && npm install
```

## Project layout

```
src/movie_synopsis/  Python package (db, schema, ingest, retrievers, api, cli, ...)
sidecar/             Node sidecar exposing PGlite (Postgres + pgvector) over a Unix socket
frontend/            Vite + React + Tailwind web UI
tests/               pytest suite (smoke + golden)
data/                movies corpus + golden_dataset.json (large files are gitignored)
```

## Running checks

```sh
ruff check src/ tests/
ruff format --check src/ tests/
pytest tests/                 # smoke tests: no corpus data needed
```

The golden regression tests (`tests/test_retrieval.py`) exercise the full movies
corpus and are auto-skipped when `data/db` is absent. To run them locally you
must first ingest the corpus:

```sh
uv run movie-synopsis db-init
uv run movie-synopsis ingest --data data/movies.json   # ~7 minutes, needs data/movies.json
```

Golden tests auto-run once `data/db` exists; run everything with `pytest tests/`.

## Code style

- Formatting and linting are enforced by ruff (`ruff check` + `ruff format`).
- Line length is 100; keep docstrings on the public API surface.
- Modules import cleanly in isolation; avoid unused imports.

## Testing the API locally

```sh
uv run movie-synopsis serve        # FastAPI + built frontend on :8000
```

Interactive API docs are served at `http://127.0.0.1:8000/docs`.

## Opening a pull request

1. Fork the repository and create a feature branch.
2. Make your change, adding tests where behaviour changes.
3. Run `ruff check`, `ruff format --check`, and `pytest tests/` locally.
4. Open the PR; CI runs the same checks on Python 3.10-3.13.

For larger changes, please open an issue first to discuss the approach.
