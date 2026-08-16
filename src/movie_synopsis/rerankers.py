"""Post-retrieval rerankers: LLM individual / batch scoring and a cross-encoder."""

from __future__ import annotations

import json
import re
import time

from .llm import complete

RERANK_PROMPT = (
    "Rate how well this document matches the search query.\n"
    "\n"
    'Query: "{query}"\n'
    "Document: {title} - {document}\n"
    "\n"
    "Consider:\n"
    "- Direct relevance to query\n"
    "- User intent (what they're looking for)\n"
    "- Content appropriateness\n"
    "\n"
    "Rate 0-10 (10 = perfect match).\n"
    "Output ONLY the number in your response, no other text or explanation.\n"
    "\n"
    "Score:"
)

BATCH_RERANK_PROMPT = (
    "Rank the documents listed below by relevance to the following search query.\n"
    "\n"
    'Query: "{query}"\n'
    "\n"
    "Documents:\n"
    "{doc_list_str}\n"
    "\n"
    "Return the document IDs in order of relevance, best match first.\n"
    "\n"
    "Your response must be a raw JSON array of integers.\n"
    "Do not wrap the JSON in Markdown. Do not use a ```json code block.\n"
    "Do not include any explanatory text.\n"
    "\n"
    "For example:\n"
    "[75, 12, 34, 2, 1]\n"
    "\n"
    "Ranking:"
)

CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-TinyBERT-L2-v2"


def _parse_score(response: str) -> float | None:
    match = re.search(r"\d+(?:\.\d+)?", response or "")
    if not match:
        return None
    return min(10.0, max(0.0, float(match.group())))


def individual_rerank(query: str, results: list[dict], attempts: int = 3) -> list[dict]:
    for result in results:
        prompt = RERANK_PROMPT.format(
            query=query,
            title=result["title"],
            document=result.get("best_chunk") or result["content"][:200],
        )
        score = None
        for _ in range(attempts):
            try:
                response = complete(prompt)
                score = _parse_score(response)
                if score is not None:
                    break
            except RuntimeError:
                pass
            time.sleep(3)
        result["rerank_score"] = score if score is not None else 0.0
        time.sleep(3)
    results.sort(key=lambda r: r["rerank_score"], reverse=True)
    return results


def batch_rerank(query: str, results: list[dict], attempts: int = 3) -> list[dict]:
    doc_list_str = "\n".join(
        f"{result['id']}: {result['title']} - {(result.get('best_chunk') or result['content'])[:200]}"
        for result in results
    )
    prompt = BATCH_RERANK_PROMPT.format(query=query, doc_list_str=doc_list_str)
    ranked_ids = None
    for _ in range(attempts):
        try:
            response = complete(prompt)
            parsed = json.loads(response)
            if (
                isinstance(parsed, list)
                and parsed
                and all(isinstance(item, int) for item in parsed)
            ):
                ranked_ids = parsed
                break
        except (json.JSONDecodeError, TypeError, RuntimeError):
            pass
        time.sleep(3)
    ranks = {doc_id: i for i, doc_id in enumerate(ranked_ids or [], 1)}
    for result in results:
        result["rerank_rank"] = ranks.get(result["id"], len(results) + 1)
    results.sort(key=lambda r: r["rerank_rank"])
    return results


def cross_encoder_rerank(query: str, results: list[dict]) -> list[dict]:
    from sentence_transformers import CrossEncoder

    pairs = [
        [query, f"{result['title']} - {(result.get('best_chunk') or result['content'])[:200]}"]
        for result in results
    ]
    try:
        model = CrossEncoder(CROSS_ENCODER_MODEL)
    except Exception:
        model = CrossEncoder(CROSS_ENCODER_MODEL, device="cpu")
    scores = model.predict(pairs)
    for result, score in zip(results, scores, strict=True):
        result["rerank_score"] = float(score)
    results.sort(key=lambda r: r["rerank_score"], reverse=True)
    return results


def rerank(query: str, results: list[dict], method: str | None = None) -> list[dict]:
    if not results:
        return results
    if method == "individual":
        return individual_rerank(query, results)
    if method == "batch":
        return batch_rerank(query, results)
    if method == "cross":
        return cross_encoder_rerank(query, results)
    return results
