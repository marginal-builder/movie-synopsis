"""Grounded-answer prompt template and the generation entry point."""

from __future__ import annotations

from .llm import complete

SYSTEM_PROMPT = """You are a RAG assistant. Answer the user's query using ONLY the retrieved documents.
Rules:
- Ground every claim in the provided documents. Do not fabricate facts, titles, or details.
- If the documents do not contain enough information, say so directly.
- Never invent documents or sources. Never leave placeholder text.
- Cite sources with [1], [2], etc. where appropriate.
- Be direct, concise, and information-dense."""

PROMPT_TEMPLATE = """Query: {query}

Documents:
{docs}

Answer:"""


def _format_documents(results: list[dict]) -> str:
    lines = []
    for i, result in enumerate(results, 1):
        text = (result.get("best_chunk") or result["content"])[:400]
        lines.append(f"[{i}] {result['title']}: {text}")
    return "\n".join(lines)


def answer(query: str, results: list[dict], mode: str = "rag") -> str:
    """Generate a grounded answer from retrieved results.

    ``mode`` is accepted for backwards compatibility, but every mode shares the
    same single prompt.
    """
    prompt = (
        f"{SYSTEM_PROMPT}\n\n{PROMPT_TEMPLATE.format(query=query, docs=_format_documents(results))}"
    )
    return complete(prompt).strip()
