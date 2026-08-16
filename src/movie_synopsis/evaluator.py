"""Golden-set evaluation: import test cases, run retrievers, persist and report metrics."""

from __future__ import annotations

import json
import uuid
from typing import Any

from .db import PgDb
from .embedders import make_embedder
from .retrievers import make_retriever

DEFAULT_EMBEDDER_CONFIG = {"type": "sentence-transformer", "model": "all-MiniLM-L6-v2"}


def resolve_titles(db: PgDb, corpus_id: str, titles: list[str]) -> list[uuid.UUID]:
    """Map a list of title strings to document ids (unknown titles are dropped)."""
    if not titles:
        return []
    rows = db.query(
        "SELECT id FROM documents WHERE corpus_id = %s AND title = ANY(%s)",
        (corpus_id, list(titles)),
    )
    return [row[0] for row in rows]


def import_golden_set(db: PgDb, corpus_id: str, name: str, path: str) -> int:
    """Load a golden set JSON file (title-keyed test cases) into the eval tables."""
    with open(path) as f:
        data = json.load(f)
    cases = data["test_cases"]
    with db.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM golden_sets WHERE corpus_id = %s AND name = %s",
            (corpus_id, name),
        )
        row = cur.fetchone()
        if row:
            golden_id = row[0]
        else:
            cur.execute(
                "INSERT INTO golden_sets (corpus_id, name) VALUES (%s, %s) RETURNING id",
                (corpus_id, name),
            )
            golden_id = cur.fetchone()[0]
        cur.execute("DELETE FROM eval_runs WHERE golden_set_id = %s", (golden_id,))
        cur.execute("DELETE FROM eval_cases WHERE golden_set_id = %s", (golden_id,))
        for case in cases:
            ids = resolve_titles(db, corpus_id, case["relevant_docs"])
            cur.execute(
                "INSERT INTO eval_cases (golden_set_id, query, relevant_doc_ids) VALUES (%s, %s, %s)",
                (golden_id, case["query"], ids),
            )
    return len(cases)


def evaluate(
    db: PgDb,
    corpus_id: str,
    golden_name: str,
    retriever_cfg: dict[str, Any],
    limit: int = 10,
    include_empty_relevant: bool = False,
) -> dict[str, Any]:
    """Run a retriever against a golden set; persist the run; return per-case + summary."""
    rows = db.query("SELECT id, config FROM corpus WHERE id = %s", (corpus_id,))
    if not rows:
        raise KeyError(f"Corpus not found: {corpus_id}")
    corpus_config = rows[0][1] or {}
    embedder = make_embedder(corpus_config.get("embedder", DEFAULT_EMBEDDER_CONFIG))
    retriever = make_retriever(retriever_cfg, embedder)

    rows = db.query(
        "SELECT id FROM golden_sets WHERE corpus_id = %s AND name = %s", (corpus_id, golden_name)
    )
    if not rows:
        raise KeyError(f"Golden set not found: {golden_name}")
    golden_id = rows[0][0]

    cases = db.query(
        "SELECT id, query, relevant_doc_ids FROM eval_cases WHERE golden_set_id = %s", (golden_id,)
    )

    with db.connect() as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO eval_runs (golden_set_id, retriever, params) VALUES (%s, %s, %s) RETURNING id",
            (golden_id, retriever_cfg.get("type", "hybrid"), json.dumps(retriever_cfg)),
        )
        run_id = cur.fetchone()[0]
        per_case = []
        for case_id, query, relevant in cases:
            if not relevant and not include_empty_relevant:
                continue
            results = retriever.retrieve(db, corpus_id, query, limit=limit)
            retrieved = [r["id"] for r in results]
            rel = set(relevant)
            n_rel = len(rel)
            n_retrieved = len(retrieved)
            n_tp = sum(1 for doc_id in retrieved if doc_id in rel)
            precision = n_tp / n_retrieved if n_retrieved else 0.0
            recall = n_tp / n_rel if n_rel else 0.0
            f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
            cur.execute(
                """
                INSERT INTO eval_results (run_id, case_id, retrieved, precision, recall, f1)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (run_id, case_id, retrieved, precision, recall, f1),
            )
            per_case.append(
                {
                    "query": query,
                    "relevant": len(relevant),
                    "hits": n_tp,
                    "precision": round(precision, 3),
                    "recall": round(recall, 3),
                    "f1": round(f1, 3),
                    "_retrieved": retrieved,
                    "_relevant": rel,
                }
            )

    all_ids = [doc_id for c in per_case for doc_id in c["_retrieved"]]
    title_rows = (
        db.query("SELECT id, title FROM documents WHERE id = ANY(%s)", (all_ids,))
        if all_ids
        else []
    )
    titles = {row[0]: row[1] for row in title_rows}
    for c in per_case:
        c["retrieved_titles"] = [
            {"title": titles.get(doc_id, str(doc_id)), "hit": doc_id in c["_relevant"]}
            for doc_id in c["_retrieved"]
        ]
        del c["_retrieved"]
        del c["_relevant"]

    n = len(per_case)
    summary = {
        "cases": n,
        "cases_with_hits": sum(1 for c in per_case if c["hits"] > 0),
        "avg_precision": round(sum(c["precision"] for c in per_case) / n, 3) if n else 0.0,
        "avg_recall": round(sum(c["recall"] for c in per_case) / n, 3) if n else 0.0,
        "avg_f1": round(sum(c["f1"] for c in per_case) / n, 3) if n else 0.0,
    }
    return {"summary": summary, "cases": per_case}
