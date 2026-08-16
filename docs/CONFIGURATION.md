# Corpus configuration

A corpus is described by a JSON config file. Pass it to `movie-synopsis ingest
--config corpus.json`, or use `--data data/movies.json` for the bundled movies
config.

```json
{
  "name": "movies",
  "loader": {
    "type": "json",
    "source": "data/movies.json",
    "records_key": "movies"
  },
  "fields": {
    "id": "id",
    "title": "title",
    "content": "description",
    "metadata": ["id"]
  },
  "chunker": {
    "type": "semantic",
    "max_chunk_size": 4,
    "overlap": 0
  },
  "embedder": {
    "type": "sentence-transformer",
    "model": "all-MiniLM-L6-v2"
  },
  "language": "english"
}
```

## Fields

| Key | Description |
|---|---|
| `name` | Unique corpus name, used by `search`/`ask`/`eval`. |
| `loader` | How records are read (see below). |
| `fields` | Mapping of record attributes to engine fields (see below). |
| `chunker` | Chunking strategy (see below). |
| `embedder` | Embedding backend (see below). |
| `language` | Text search configuration language (default `english`). |

## Loader

- `{"type": "json", "source": "...", "records_key": "movies"}` — a JSON array
  (or an object whose `records_key` value is the array). When `records_key` is
  omitted, the whole document is treated as the array (an object is flattened to
  its values).
- `{"type": "jsonl", "source": "..."}` — one JSON object per line.
- `{"type": "csv", "source": "..."}` — parsed with `csv.DictReader`.

## Fields mapping

- `id` — record key used as the external id (idempotent upserts).
- `title` — record key for the document title.
- `content` — record key for the text to chunk and search.
- `metadata` — list of record keys to copy verbatim into the document's JSONB
  metadata (useful for faceting / inspection later).

## Chunkers

| `type` | Params | Behaviour |
|---|---|---|
| `semantic` | `max_chunk_size` (default 4), `overlap` (default 0) | Groups sentences into windows; the default and best fit for prose. |
| `fixed` | `chunk_size` (default 200), `overlap` (default 1) | Word-window chunking. |
| `token` | `token_limit` (default 256), `overlap` (default 0) | Token-count windows (whitespace-tokenised). |

## Embedders

- `{"type": "sentence-transformer", "model": "all-MiniLM-L6-v2"}` — the default,
  384-dimensional; must match the schema's `vector(384)` column.
- `{"type": "clip", "model": "clip-ViT-B-32"}` — CLIP text embeddings (and image
  embeddings via `ClipEmbedder.embed_image`).

## Retrieval parameters

`search`, `ask`, and `eval` accept `mode` (`vector`, `fts`, `hybrid`) and, for
hybrid, optional overrides:

| Param | Meaning |
|---|---|
| `weights` | Map overriding `{"vector": 4.0, "and": 1.0, "or": 1.0}`. |
| `k` | RRF smoothing constant (default 60). |
| `limit` | Number of results (default 5-10 depending on the caller). |
| `rerank` | `individual`, `batch` (LLM), or `cross` (cross-encoder). |

## Example files

See `examples/movies.config.json` for a ready-to-use corpus config.
