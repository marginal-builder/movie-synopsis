"""Golden-set regression tests against the full movies corpus.

These lock in the empirically-tuned retrieval quality numbers. They require the
ingested PGlite store in ``data/db`` (see the README) and are auto-skipped when
that data is not present, so the default ``pytest`` run works on a fresh clone.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from movie_synopsis.db import PgDb
from movie_synopsis.engine import CorpusStore

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
GOLDEN = json.loads((DATA_DIR / "golden_dataset.json").read_text())

pytestmark = pytest.mark.golden


@pytest.fixture(scope="module")
def store():
    if not (DATA_DIR / "db").is_dir():
        pytest.skip(
            "data/db not found - ingest the movies corpus first (see README, 'Ingest the corpus')"
        )
    db = PgDb(data_dir=str(DATA_DIR / "db"))
    try:
        yield CorpusStore(db)
    finally:
        db.close()


def _search(store, mode, limit=10):
    stats = {"recall": 0, "mrr_sum": 0.0}
    for case in GOLDEN["test_cases"]:
        relevant = set(case["relevant_docs"])
        results = store.search("movies", case["query"], mode=mode, limit=limit)
        titles = [r["title"] for r in results]
        hits = sum(1 for t in titles if t in relevant)
        mrr = next((1.0 / i for i, t in enumerate(titles, 1) if t in relevant), 0.0)
        if hits > 0:
            stats["recall"] += 1
        stats["mrr_sum"] += mrr
    return stats


def test_hybrid_recall_golden(store):
    stats = _search(store, "hybrid")
    total = len(GOLDEN["test_cases"])
    assert stats["recall"] >= total - 1, f"hybrid recall {stats['recall']}/{total}"


def test_hybrid_beat_vector_recall(store):
    v_stats = _search(store, "vector")
    h_stats = _search(store, "hybrid")
    assert h_stats["recall"] >= v_stats["recall"]


def test_paddington_top1(store):
    results = store.search("movies", "cute british bear marmalade", mode="hybrid", limit=10)
    assert results[0]["title"] == "Paddington"


def test_ted_top1(store):
    results = store.search("movies", "talking teddy bear comedy", mode="hybrid", limit=10)
    assert results[0]["title"] == "Ted"


def test_rush_top1(store):
    results = store.search("movies", "car racing", mode="hybrid", limit=10)
    assert results[0]["title"] == "Rush"


def test_wedding_rescued(store):
    results = store.search("movies", "romantic comedy wedding", mode="hybrid", limit=10)
    titles = [r["title"] for r in results]
    assert any(
        t in titles for t in ("27 Dresses", "Runaway Bride", "Just Go with It", "Wedding Crashers")
    )
