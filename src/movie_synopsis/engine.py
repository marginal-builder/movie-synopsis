"""High-level CorpusStore facade tying together retrieval, reranking, and corpus metadata."""

from __future__ import annotations

from typing import Any

from .db import PgDb
from .embedders import make_embedder
from .rerankers import rerank
from .retrievers import FtsRetriever, HybridRetriever, VectorRetriever


class CorpusStore:
    """High-level facade over PgDb for a single corpus: search, stats, listing."""

    def __init__(self, db: PgDb) -> None:
        self.db = db
        self._embedders: dict[str, Any] = {}

    def _embedder(self, name: str):
        if name not in self._embedders:
            corpus = self.get_corpus(name)
            if corpus is None:
                raise KeyError(f"Corpus not found: {name}")
            self._embedders[name] = make_embedder(corpus["config"].get("embedder", {}))
        return self._embedders[name]

    def get_corpus_id(self, name: str) -> str | None:
        rows = self.db.query("SELECT id FROM corpus WHERE name = %s", (name,))
        return rows[0][0] if rows else None

    def get_corpus(self, name: str) -> dict[str, Any] | None:
        rows = self.db.query(
            "SELECT id, name, config, created_at FROM corpus WHERE name = %s", (name,)
        )
        if not rows:
            return None
        row = rows[0]
        return {
            "id": row[0],
            "name": row[1],
            "config": row[2],
            "created_at": row[3].isoformat(),
        }

    def list_corpora(self) -> list[dict[str, Any]]:
        rows = self.db.query("SELECT id, name, created_at FROM corpus ORDER BY name")
        return [{"id": r[0], "name": r[1], "created_at": r[2].isoformat()} for r in rows]

    def stats(self, name: str) -> dict[str, Any] | None:
        corpus_id = self.get_corpus_id(name)
        if corpus_id is None:
            return None
        rows = self.db.query(
            """
            SELECT d.corpus_id,
                   count(DISTINCT d.id) AS documents,
                   COALESCE(SUM(x.n), 0) AS chunks,
                   COALESCE(round(AVG(x.n)), 0) AS avg_chunks_per_doc
            FROM documents d
            LEFT JOIN LATERAL (
                SELECT count(*) AS n FROM chunks WHERE document_id = d.id
            ) x ON true
            WHERE d.corpus_id = %s
            GROUP BY d.corpus_id
            """,
            (corpus_id,),
        )
        if not rows:
            return {"documents": 0, "chunks": 0, "avg_chunks_per_doc": 0}
        return {
            "documents": int(rows[0][1]),
            "chunks": int(rows[0][2]),
            "avg_chunks_per_doc": int(rows[0][3]),
        }

    def search(
        self,
        name: str,
        query: str,
        mode: str = "hybrid",
        limit: int = 5,
        rerank_method: str | None = None,
        **params: Any,
    ) -> list[dict[str, Any]]:
        corpus_id = self.get_corpus_id(name)
        if corpus_id is None:
            raise KeyError(f"Corpus not found: {name}")
        corpus = self.get_corpus(name)
        embedder = self._embedder(name)
        language = corpus["config"].get("language", "english")

        if mode == "vector":
            retriever = VectorRetriever(embedder)
        elif mode == "fts":
            retriever = FtsRetriever(language)
        else:
            retriever = HybridRetriever(embedder, language)

        results = retriever.retrieve(self.db, corpus_id, query, limit=limit, **params)
        return rerank(query, results, rerank_method)
