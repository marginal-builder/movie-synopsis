"""FastAPI application for the movie_synopsis package.

The API exposes corpus browsing, hybrid search, LLM-grounded answers, and the
golden-set evaluation harness over HTTP. When ``frontend/dist`` exists it is
mounted as static files so a single ``movie-synopsis serve`` process runs the
whole application.

Run it with::

    MOVIE_SYNOPSIS_DATA_DIR=data/db uvicorn movie_synopsis.api:app
"""

from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .db import PgDb
from .engine import CorpusStore
from .evaluator import evaluate, import_golden_set
from .generation import answer

DATA_DIR = os.environ.get("MOVIE_SYNOPSIS_DATA_DIR", "data/db")
DEFAULT_CORPUS = "movies"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Bootstrap the shared database connection and corpus store on startup."""
    _app.state.db = PgDb(data_dir=DATA_DIR)
    _app.state.store = CorpusStore(_app.state.db)
    try:
        yield
    finally:
        _app.state.db.close()


app = FastAPI(
    title="Movie Synopsis",
    description="Search 5,000 film synopses by scene, genre, or feeling: hybrid retrieval, LLM-grounded answers, and golden-set evaluation.",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, description="Natural-language or keyword query.")
    corpus: str = Field(default=DEFAULT_CORPUS, description="Corpus name.")
    mode: str = Field(default="hybrid", description="Retriever: vector, fts, or hybrid.")
    limit: int = Field(default=10, ge=1, le=50, description="Number of results.")
    rerank: str | None = Field(default=None, description="Reranker: individual, batch, or cross.")
    weights: dict[str, float] | None = Field(
        default=None, description="Override hybrid RRF weights: {vector, and, or}."
    )
    k: int | None = Field(default=None, description="Override the RRF k parameter.")


class AskRequest(SearchRequest):
    generation_mode: str = Field(
        default="rag",
        description="Accepted for backwards compatibility; all modes share the same prompt.",
    )


class EvalRequest(BaseModel):
    corpus: str = DEFAULT_CORPUS
    golden: str = Field(min_length=1, description="Name of the imported golden set.")
    mode: str = "hybrid"
    limit: int = Field(default=10, ge=1, le=50)
    weights: dict[str, float] | None = None
    k: int | None = None


class EvalImportRequest(BaseModel):
    corpus: str = DEFAULT_CORPUS
    name: str = Field(min_length=1, description="Name to store the golden set under.")
    path: str = Field(min_length=1, description="Path to a golden-set JSON file.")


class ChunkModel(BaseModel):
    chunk_index: int
    content: str
    metadata: dict[str, Any]


class SearchResultModel(BaseModel):
    id: uuid.UUID
    title: str
    content: str
    score: float
    best_chunk: str | None = None
    rank: int | None = None
    nmatched: int | None = None
    rerank_score: float | None = None
    rerank_rank: int | None = None


class SearchResponse(BaseModel):
    query: str
    mode: str
    results: list[SearchResultModel]


class AskResponse(SearchResponse):
    answer: str


class RetrievedDocModel(BaseModel):
    title: str
    hit: bool


class EvalCaseModel(BaseModel):
    query: str
    relevant: int
    hits: int
    precision: float
    recall: float
    f1: float
    retrieved_titles: list[RetrievedDocModel]


class EvalSummaryModel(BaseModel):
    cases: int
    cases_with_hits: int
    avg_precision: float
    avg_recall: float
    avg_f1: float


class EvalResponse(BaseModel):
    summary: EvalSummaryModel
    cases: list[EvalCaseModel]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _params(weights: dict[str, float] | None, k: int | None) -> dict[str, Any]:
    """Flatten retriever overrides into kwargs for CorpusStore.search."""
    params: dict[str, Any] = {}
    if weights:
        params.update(weights)
    if k is not None:
        params["k"] = k
    return params


def _require_corpus(name: str) -> str:
    """Resolve a corpus name to its id or raise 404."""
    corpus_id = app.state.store.get_corpus_id(name)
    if corpus_id is None:
        raise HTTPException(404, f"Corpus not found: {name}")
    return corpus_id


# ---------------------------------------------------------------------------
# Health & corpora
# ---------------------------------------------------------------------------


@app.get("/api/health")
def health() -> dict[str, Any]:
    """Report service and database health."""
    try:
        app.state.store.list_corpora()
        db_ok = True
    except Exception:  # noqa: BLE001 - any failure means degraded
        db_ok = False
    return {"status": "ok" if db_ok else "degraded", "db": db_ok}


@app.get("/api/corpora")
def corpora() -> list[dict[str, Any]]:
    """List available corpora."""
    return app.state.store.list_corpora()


@app.get("/api/corpora/{name}")
def corpus_info(name: str) -> dict[str, Any]:
    """Return corpus config plus document/chunk statistics."""
    corpus = app.state.store.get_corpus(name)
    if corpus is None:
        raise HTTPException(404, f"Corpus not found: {name}")
    return {**corpus, "stats": app.state.store.stats(name)}


# ---------------------------------------------------------------------------
# Document browsing
# ---------------------------------------------------------------------------


@app.get("/api/corpora/{name}/documents")
def documents(
    name: str,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    q: str | None = Query(default=None, description="Case-insensitive title filter."),
) -> dict[str, Any]:
    """Page through a corpus's documents, optionally filtering by title."""
    corpus_id = _require_corpus(name)
    title_filter = f"%{q}%"
    if q:
        rows = app.state.db.query(
            """
            SELECT id, title, metadata, length(content) AS content_length, created_at
            FROM documents WHERE corpus_id = %s AND title ILIKE %s
            ORDER BY title LIMIT %s OFFSET %s
            """,
            (corpus_id, title_filter, limit, offset),
        )
        total = app.state.db.query(
            "SELECT count(*) FROM documents WHERE corpus_id = %s AND title ILIKE %s",
            (corpus_id, title_filter),
        )[0][0]
    else:
        rows = app.state.db.query(
            """
            SELECT id, title, metadata, length(content) AS content_length, created_at
            FROM documents WHERE corpus_id = %s ORDER BY title LIMIT %s OFFSET %s
            """,
            (corpus_id, limit, offset),
        )
        total = app.state.db.query(
            "SELECT count(*) FROM documents WHERE corpus_id = %s", (corpus_id,)
        )[0][0]
    return {
        "total": total,
        "offset": offset,
        "documents": [
            {"id": str(r[0]), "title": r[1], "metadata": r[2], "content_length": r[3]} for r in rows
        ],
    }


@app.get("/api/corpora/{name}/documents/{doc_id}/chunks", response_model=list[ChunkModel])
def document_chunks(name: str, doc_id: str) -> list[ChunkModel]:
    """Return a document's chunks in order."""
    _require_corpus(name)
    rows = app.state.db.query(
        """
        SELECT chunk_index, content, metadata
        FROM chunks WHERE document_id = %s ORDER BY chunk_index
        """,
        (doc_id,),
    )
    return [ChunkModel(chunk_index=r[0], content=r[1], metadata=r[2]) for r in rows]


# ---------------------------------------------------------------------------
# Search & generation
# ---------------------------------------------------------------------------


@app.get("/api/search", response_model=SearchResponse)
def search(
    corpus: str = DEFAULT_CORPUS,
    q: str = Query(..., min_length=1),
    mode: str = "hybrid",
    limit: int = Query(default=10, ge=1, le=50),
    rerank: str | None = None,
) -> SearchResponse:
    """Retrieve documents for a query across the configured retrievers."""
    try:
        results = app.state.store.search(corpus, q, mode=mode, limit=limit, rerank_method=rerank)
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
    return SearchResponse(query=q, mode=mode, results=results)


@app.post("/api/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    """Retrieve documents, then generate a grounded answer from an LLM."""
    try:
        results = app.state.store.search(
            req.corpus,
            req.query,
            mode=req.mode,
            limit=req.limit,
            rerank_method=req.rerank,
            **_params(req.weights, req.k),
        )
    except KeyError as e:
        raise HTTPException(404, str(e)) from e
    if not results:
        return AskResponse(
            query=req.query, mode=req.mode, answer="No relevant documents found.", results=[]
        )
    try:
        response = answer(req.query, results, mode=req.generation_mode)
    except RuntimeError as e:
        raise HTTPException(502, f"LLM generation failed: {e}") from e
    return AskResponse(query=req.query, mode=req.mode, answer=response, results=results)


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------


@app.post("/api/eval/import")
def eval_import(req: EvalImportRequest) -> dict[str, int]:
    """Import a title-keyed golden set JSON file into the eval tables."""
    _require_corpus(req.corpus)
    if not os.path.isfile(req.path):
        raise HTTPException(400, f"Golden set file not found: {req.path}")
    n = import_golden_set(app.state.db, _require_corpus(req.corpus), req.name, req.path)
    return {"imported_cases": n}


@app.post("/api/eval/run", response_model=EvalResponse)
def eval_run(req: EvalRequest) -> EvalResponse:
    """Evaluate a retriever against a golden set; returns per-case and summary metrics."""
    retriever_cfg: dict[str, Any] = {"type": req.mode}
    if req.weights or req.k is not None:
        retriever_cfg.update(_params(req.weights, req.k))
    try:
        return evaluate(
            app.state.db, _require_corpus(req.corpus), req.golden, retriever_cfg, limit=req.limit
        )
    except KeyError as e:
        raise HTTPException(404, str(e)) from e


# ---------------------------------------------------------------------------
# Static frontend
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
