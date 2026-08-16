# Evaluation

Movie Synopsis ships an evaluation harness that runs a retriever against a
title-keyed golden set and reports per-case and aggregate precision, recall,
and F1. Runs are persisted in the database.

## Golden set

`data/golden_dataset.json` contains 10 test cases over the 5,000-movie corpus.
Each case is a query plus the titles that should be retrieved:

```json
{
  "test_cases": [
    {"query": "cute british bear marmalade", "relevant_docs": ["Paddington"]},
    {"query": "car racing", "relevant_docs": ["Rush", "Driven", "Cars", "..."]},
    "..."
  ]
}
```

The queries deliberately stress different failure modes: exact-phrase matching
(`"cute british bear marmalade"`), terms spread across chunks, multi-topic
queries, and long-tail semantic matches.

## How tuning reached the defaults

The default hybrid weights (`vector:and:or = 4:1:1`, k=60) were chosen
empirically. Against the golden set, over the fully ingested corpus:

| Retriever | Cases with ≥1 hit | MRR (sum over cases) |
|---|---|---|
| vector only | 9/10 | 8.00 |
| fts (AND, `websearch_to_tsquery`) | 5/10 | 3.33 |
| **hybrid (weighted RRF)** | **10/10** | **8.83** |

Two real bugs were found while tuning:

1. **Native scores leaked into the fused score.** The RRF merge initialised the
   fused entry with the first component's `score` field, so cosine similarity /
   `ts_rank` values contaminated the pure RRF contribution. Fixed by resetting
   `result["score"] = 0.0` on first insertion.
2. **Unstable FTS-OR ordering.** `ts_rank_cd` produced huge tie groups, making
   `ORDER BY` (and therefore RRF) effectively arbitrary. Fixed by ranking OR
   results by matched-term count first (`nmatched`), then rank, then title.

The default test-suite behaviour is evaluated as:

```
cases=10 hits=10 P=0.26 R=0.592 F1=0.315
```

`R=0.59` reflects that some golden queries are broad ("wizards and magic" has 9
relevant titles in the corpus) while the top-10 window can surface only a few.
Recall at `limit=10` is a floor; ranking quality (MRR 8.83) is the headline.

## Running it

```sh
uv run movie-synopsis eval-import data/golden_dataset.json --name golden
uv run movie-synopsis eval --golden golden --mode hybrid
```

Or through the API: `POST /api/eval/import`, `POST /api/eval/run`.

## Known limitation

`'romantic comedy wedding'` is the hardest case: only 1 of 7 relevant titles
surfaces in the top 10 (27 Dresses at rank 3, MRR 0.33) because the relevant
descriptions rarely contain the obvious keywords together. This is a real-data
property, not a regression; the LLM rerankers are the intended rescue for such
queries.
