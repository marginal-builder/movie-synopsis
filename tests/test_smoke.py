"""End-to-end pipeline smoke tests that run against a fresh PGlite instance in a temp dir.

These need no pre-existing corpus: they create the schema, ingest a handful of
documents, exercise all three retrievers, verify idempotent re-ingestion, and run
the evaluation harness. They are the CI-runnable subset of the test suite.
"""

from __future__ import annotations

import json

import pytest

from movie_synopsis.config import CorpusConfig
from movie_synopsis.db import PgDb
from movie_synopsis.engine import CorpusStore
from movie_synopsis.evaluator import evaluate, import_golden_set
from movie_synopsis.ingest import ingest_corpus
from movie_synopsis.schema import ensure_schema

DOCS = [
    {
        "id": 1,
        "title": "Paddington",
        "description": (
            "A cute British bear from deepest, darkest Peru arrives in London, "
            "loves marmalade sandwiches, and finds a home with the Brown family."
        ),
    },
    {
        "id": 2,
        "title": "Ted",
        "description": (
            "A talking teddy bear comes to life, keeps his friendship with John, "
            "and they get into raunchy comedy adventures in Boston."
        ),
    },
    {
        "id": 3,
        "title": "Rush",
        "description": (
            "The true story of the fierce car racing rivalry between James Hunt "
            "and Niki Lauda on the 1970s Formula One circuit."
        ),
    },
    {
        "id": 4,
        "title": "Cooking with Zombies",
        "description": (
            "A chef teaches survivors how to prepare food during a zombie "
            "apocalypse in this horror comedy."
        ),
    },
]

GOLDEN = {
    "test_cases": [
        {"query": "cute british bear marmalade", "relevant_docs": ["Paddington"]},
        {"query": "zombie horror comedy", "relevant_docs": ["Cooking with Zombies"]},
    ]
}


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    data_dir = tmp_path_factory.mktemp("db")
    source = tmp_path_factory.mktemp("data") / "docs.json"
    source.write_text(json.dumps({"movies": DOCS}))
    config = CorpusConfig(
        name="movies",
        loader={"type": "json", "source": str(source), "records_key": "movies"},
        fields={"id": "id", "title": "title", "content": "description", "metadata": ["id"]},
        chunker={"type": "semantic", "max_chunk_size": 4},
        embedder={"type": "sentence-transformer", "model": "all-MiniLM-L6-v2"},
    )
    db = PgDb(data_dir=str(data_dir))
    try:
        ensure_schema(db.connect())
        stats = ingest_corpus(db, config)
        assert stats.documents_new == len(DOCS)
        assert stats.chunks_inserted >= len(DOCS)
        yield CorpusStore(db), db, config
    finally:
        db.close()


def _titles(results):
    return [r["title"] for r in results]


def test_stats(store):
    cs, _, _ = store
    stats = cs.stats("movies")
    assert stats["documents"] == len(DOCS)
    assert stats["chunks"] >= len(DOCS)


def test_vector_search(store):
    cs, _, _ = store
    results = cs.search("movies", "a marmalade-loving bear in london", mode="vector", limit=5)
    assert results[0]["title"] == "Paddington"


def test_fts_search(store):
    cs, _, _ = store
    results = cs.search("movies", "zombie apocalypse horror comedy", mode="fts", limit=5)
    assert results[0]["title"] == "Cooking with Zombies"


def test_hybrid_search(store):
    cs, _, _ = store
    results = cs.search("movies", "cute british bear marmalade", mode="hybrid", limit=5)
    assert results[0]["title"] == "Paddington"
    assert all("rank" in r for r in results)


def test_hybrid_fts_terms_spread_across_chunks(store):
    cs, _, _ = store
    # "racing rivalry formula" all appear in the same sentence; hybrid still finds Rush.
    results = cs.search("movies", "formula one racing", mode="hybrid", limit=5)
    assert any(r["title"] == "Rush" for r in results)


def test_search_unknown_corpus(store):
    cs, _, _ = store
    with pytest.raises(KeyError):
        cs.search("nope", "query", mode="hybrid")


def test_reingest_is_idempotent(store):
    _, db, config = store
    stats = ingest_corpus(db, config)
    assert stats.documents_new == 0
    assert stats.documents_updated == 0
    assert stats.documents_skipped == len(DOCS)


def test_golden_import_and_evaluate(store, tmp_path):
    cs, db, _ = store
    golden_file = tmp_path / "golden.json"
    golden_file.write_text(json.dumps(GOLDEN))
    corpus_id = cs.get_corpus_id("movies")
    n = import_golden_set(db, corpus_id, "smoke", str(golden_file))
    assert n == 2
    result = evaluate(db, corpus_id, "smoke", {"type": "hybrid"}, limit=5)
    assert result["summary"]["cases"] == 2
    assert result["summary"]["cases_with_hits"] == 2
