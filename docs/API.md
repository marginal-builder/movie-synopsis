# API reference

Base URL: `http://127.0.0.1:8000`. Interactive OpenAPI docs are served at
`/docs`. Set `MOVIE_SYNOPSIS_DATA_DIR` before starting the server to point at a
different PGlite store (default `data/db`).

All corpus names default to `movies`.

## Health & corpora

### `GET /api/health`

```json
{"status": "ok", "db": true}
```

### `GET /api/corpora`

```json
[{"id": "...", "name": "movies", "created_at": "2026-08-16T00:00:00+00:00"}]
```

### `GET /api/corpora/{name}`

```json
{
  "id": "...",
  "name": "movies",
  "config": {"loader": {...}, "fields": {...}},
  "created_at": "...",
  "stats": {"documents": 5000, "chunks": 56533, "avg_chunks_per_doc": 11}
}
```

## Document browsing

### `GET /api/corpora/{name}/documents?offset=0&limit=20&q=marmalade`

`q` filters titles case-insensitively. Response: `{total, offset, documents}`,
where each document is `{id, title, metadata, content_length}`.

### `GET /api/corpora/{name}/documents/{doc_id}/chunks`

```json
[{"chunk_index": 0, "content": "...", "metadata": {}}]
```

## Search

### `GET /api/search?q=...&mode=hybrid&limit=10&rerank=`

Query params: `q` (required), `mode` (`vector|fts|hybrid`), `limit` (1-50),
`rerank` (`individual|batch|cross`).

```json
{
  "query": "cute british bear marmalade",
  "mode": "hybrid",
  "results": [
    {
      "id": "...",
      "title": "Paddington",
      "content": "When a young Peruvian bear...",
      "score": 0.086,
      "best_chunk": "The cub emerges from the luggage...",
      "rank": 1
    }
  ]
}
```

## Generation

### `POST /api/ask`

```json
{
  "query": "cute british bear marmalade",
  "corpus": "movies",
  "mode": "hybrid",
  "limit": 5,
  "generation_mode": "rag",
  "rerank": null,
  "weights": null,
  "k": null
}
```

`generation_mode` is accepted for backwards compatibility; all modes share the
same grounded-answer prompt. Returns `{query, mode, answer, results}`.
Requires an LLM API key (`.env`);
returns `502` when no provider succeeds.

## Evaluation

### `POST /api/eval/import`

```json
{"corpus": "movies", "name": "golden", "path": "data/golden_dataset.json"}
```

Returns `{"imported_cases": 10}`.

### `POST /api/eval/run`

```json
{"corpus": "movies", "golden": "golden", "mode": "hybrid", "limit": 10}
```

Returns per-case and aggregate metrics. Each case includes the retrieved
documents (with `hit: true` when the document was in the golden set):

```json
{
  "summary": {"cases": 10, "cases_with_hits": 10, "avg_precision": 0.26, "avg_recall": 0.592, "avg_f1": 0.315},
  "cases": [
    {
      "query": "cute british bear marmalade",
      "relevant": 1,
      "hits": 1,
      "precision": 0.1,
      "recall": 1.0,
      "f1": 0.182,
      "retrieved_titles": [
        {"title": "Paddington", "hit": true},
        {"title": "The Bear", "hit": false}
      ]
    }
  ]
}
```

## Errors

Failures use standard FastAPI error bodies: `{"detail": "..."}` with 400/404/502
status codes. Corpus, golden set, or unknown retriever references raise 404;
missing golden files raise 400; LLM failures raise 502.
