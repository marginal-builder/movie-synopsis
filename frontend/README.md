# Movie Synopsis web UI

The interactive frontend for Movie Synopsis: a dark, editorial search interface
over the movie-synopsis corpus.

## Features

- **Search** — natural-language query with retriever mode (`hybrid` / `vector` /
  `fts`), result count, and optional reranking behind an "Advanced" disclosure.
- **Grounded answers** — "Answer with AI" synthesizes a cited answer from the
  retrieved scenes and renders it as markdown.
- **Document detail** — click a result to read its full synopsis chunk by chunk.
- **Evaluate** — compare retriever modes against the golden set and inspect
  which documents each query retrieved.

## Stack

Vite + React + TypeScript, Tailwind CSS v4, Radix UI primitives, lucide icons,
Fraunces + Inter via Fontsource.

## Running

```sh
npm install
npm run dev        # Vite on :5173, proxies /api to 127.0.0.1:8000
```

The dev server expects the API running on port 8000:

```sh
MOVIE_SYNOPSIS_DATA_DIR=../data/db uv run uvicorn movie_synopsis.api:app --port 8000
```

For production the frontend is built with `npm run build` into `dist/`, which
the FastAPI app serves statically — a single `movie-synopsis serve` process runs
everything.

## Scripts

| Script | Purpose |
|---|---|
| `npm run dev` | Vite dev server with HMR |
| `npm run build` | Type-check + production build to `dist/` |
| `npm run preview` | Serve the built `dist/` locally |
| `npm run lint` | oxlint |
