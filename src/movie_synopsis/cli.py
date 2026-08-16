"""Command-line interface: db-init, ingest, search, ask, eval-import, eval, serve."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Sequence

from .config import CorpusConfig, default_movies_config
from .db import PgDb
from .engine import CorpusStore
from .evaluator import evaluate, import_golden_set
from .generation import answer
from .ingest import ingest_corpus
from .schema import ensure_schema

DATA_DIR = os.environ.get("MOVIE_SYNOPSIS_DATA_DIR", "data/db")


def _db() -> PgDb:
    return PgDb(data_dir=DATA_DIR)


def cmd_db_init(_args) -> None:
    with _db() as db:
        ensure_schema(db.connect())
        print("schema ready")


def cmd_ingest(args) -> None:
    config: CorpusConfig
    if args.config:
        config = CorpusConfig.from_file(args.config)
    else:
        if not args.data:
            print("error: provide --config or --data", file=sys.stderr)
            sys.exit(1)
        config = default_movies_config(args.data)
    with _db() as db:
        ensure_schema(db.connect())
        stats = ingest_corpus(db, config)
        print(stats)


def cmd_search(args) -> None:
    with _db() as db:
        store = CorpusStore(db)
        try:
            results = store.search(
                args.corpus, args.query, mode=args.mode, limit=args.limit, rerank_method=args.rerank
            )
        except KeyError as e:
            print(f"error: {e}", file=sys.stderr)
            sys.exit(1)
        for i, r in enumerate(results, 1):
            chunk = r.get("best_chunk") or r["content"][:200]
            print(f"{i:>2}. {r['title']}  [{r['score']:.4f}]")
            print(f"    {chunk[:160]}")


def cmd_ask(args) -> None:
    with _db() as db:
        store = CorpusStore(db)
        try:
            results = store.search(
                args.corpus, args.query, mode=args.mode, limit=args.limit, rerank_method=args.rerank
            )
        except KeyError as e:
            print(f"error: {e}", file=sys.stderr)
            sys.exit(1)
        if not results:
            print("No relevant documents found.")
            return
        response = answer(args.query, results)
        print(response)


def cmd_eval_import(args) -> None:
    with _db() as db:
        store = CorpusStore(db)
        corpus_id = store.get_corpus_id(args.corpus)
        if corpus_id is None:
            print(f"error: corpus not found: {args.corpus}", file=sys.stderr)
            sys.exit(1)
        n = import_golden_set(db, corpus_id, args.name, args.path)
        print(f"imported {n} eval cases")


def cmd_eval(args) -> None:
    with _db() as db:
        store = CorpusStore(db)
        corpus_id = store.get_corpus_id(args.corpus)
        if corpus_id is None:
            print(f"error: corpus not found: {args.corpus}", file=sys.stderr)
            sys.exit(1)
        cfg = {"type": args.mode}
        result = evaluate(db, corpus_id, args.golden, cfg, limit=args.limit)
        s = result["summary"]
        print(
            f"cases={s['cases']} hits={s['cases_with_hits']} "
            f"P={s['avg_precision']} R={s['avg_recall']} F1={s['avg_f1']}"
        )
        for c in result["cases"]:
            print(
                f"  {c['query']!r}: hits={c['hits']}/{c['relevant']} "
                f"P={c['precision']} R={c['recall']} F1={c['f1']}"
            )


def cmd_serve(args) -> None:
    import uvicorn

    uvicorn.run("movie_synopsis.api:app", host=args.host, port=args.port, reload=args.reload)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="movie-synopsis")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("db-init", help="create schema tables").set_defaults(func=cmd_db_init)

    p = sub.add_parser("ingest", help="ingest a corpus into PGlite")
    p.add_argument("--config", help="path to a corpus config JSON file")
    p.add_argument("--data", help="path to movies.json (uses default movies config)")
    p.set_defaults(func=cmd_ingest)

    p = sub.add_parser("search", help="retrieve documents")
    p.add_argument("query")
    p.add_argument("--corpus", default="movies")
    p.add_argument("--mode", choices=["vector", "fts", "hybrid"], default="hybrid")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--rerank", choices=["individual", "batch", "cross"], default=None)
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("ask", help="retrieve + generate an answer")
    p.add_argument("query")
    p.add_argument("--corpus", default="movies")
    p.add_argument("--mode", choices=["vector", "fts", "hybrid"], default="hybrid")
    p.add_argument("--limit", type=int, default=5)
    p.add_argument("--rerank", choices=["individual", "batch", "cross"], default=None)
    p.set_defaults(func=cmd_ask)

    p = sub.add_parser("eval-import", help="import a golden set JSON")
    p.add_argument("path")
    p.add_argument("--corpus", default="movies")
    p.add_argument("--name", default="golden")
    p.set_defaults(func=cmd_eval_import)

    p = sub.add_parser("eval", help="evaluate a retriever against a golden set")
    p.add_argument("--corpus", default="movies")
    p.add_argument("--golden", default="golden")
    p.add_argument("--mode", choices=["vector", "fts", "hybrid"], default="hybrid")
    p.add_argument("--limit", type=int, default=10)
    p.set_defaults(func=cmd_eval)

    p = sub.add_parser("serve", help="run the FastAPI server")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--reload", action="store_true")
    p.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
