"""Chunking strategies: fixed-size, sentence (semantic), and token windows."""

from __future__ import annotations

import re
from typing import Any, Protocol


class Chunk:
    __slots__ = ("content", "index")

    def __init__(self, index: int, content: str) -> None:
        self.index = index
        self.content = content


class Chunker(Protocol):
    def chunk(self, text: str, **params: Any) -> list[Chunk]: ...


class FixedSizeChunker:
    """Word-window chunking with configurable overlap."""

    def __init__(self, chunk_size: int = 200, overlap: int = 1) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str, **params: Any) -> list[Chunk]:
        chunk_size = params.get("chunk_size", self.chunk_size)
        overlap = params.get("overlap", self.overlap)
        words = text.split()
        chunks: list[Chunk] = []
        i = 0
        index = 0
        step = max(1, chunk_size - overlap)
        while i < len(words):
            chunks.append(Chunk(index, " ".join(words[i : i + chunk_size])))
            index += 1
            i += step
        return chunks


class SemanticChunker:
    """Sentence-boundary chunking: max_chunk_size sentences per chunk."""

    def __init__(self, max_chunk_size: int = 4, overlap: int = 0) -> None:
        self.max_chunk_size = max_chunk_size
        self.overlap = overlap

    def chunk(self, text: str, **params: Any) -> list[Chunk]:
        max_chunk_size = params.get("max_chunk_size", self.max_chunk_size)
        overlap = params.get("overlap", self.overlap)
        stripped = text.strip()
        if not stripped:
            return []
        sentences = re.split(r"(?<=[.!?])\s+", stripped)
        if len(sentences) == 1 and not re.search(r"[.!?]$", sentences[0]):
            sentences = [stripped]
        sentences = [s.strip() for s in sentences if s.strip()]
        chunks: list[Chunk] = []
        i = 0
        index = 0
        step = max(1, max_chunk_size - overlap)
        while i < len(sentences):
            chunks.append(Chunk(index, " ".join(sentences[i : i + max_chunk_size])))
            index += 1
            i += step
        return chunks


class TokenChunker:
    """Token-count chunking with configurable overlap."""

    def __init__(self, token_limit: int = 256, overlap: int = 0) -> None:
        self.token_limit = token_limit
        self.overlap = overlap

    def chunk(self, text: str, **params: Any) -> list[Chunk]:
        token_limit = params.get("token_limit", self.token_limit)
        overlap = params.get("overlap", self.overlap)
        words = text.split()
        chunks: list[Chunk] = []
        i = 0
        index = 0
        step = max(1, token_limit - overlap)
        while i < len(words):
            chunks.append(Chunk(index, " ".join(words[i : i + token_limit])))
            index += 1
            i += step
        return chunks


CHUNKERS = {
    "fixed": FixedSizeChunker,
    "semantic": SemanticChunker,
    "token": TokenChunker,
}


def make_chunker(config: dict[str, Any]) -> Chunker:
    ctype = config.get("type", "semantic")
    params = {k: v for k, v in config.items() if k != "type"}
    if ctype not in CHUNKERS:
        raise ValueError(f"Unknown chunker type: {ctype}")
    return CHUNKERS[ctype](**params)
