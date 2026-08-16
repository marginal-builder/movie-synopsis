"""Embedding backends (sentence-transformers, CLIP) and pgvector literal serialization."""

from __future__ import annotations

from typing import Any, Protocol

import numpy as np


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    name = "sentence-transformer"

    def __init__(self, model: str = "all-MiniLM-L6-v2") -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model)
        self.model_name = model
        self.dim = self.model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, show_progress_bar=False)

    def embed_query(self, text: str) -> np.ndarray:
        return self.model.encode([text], show_progress_bar=False)[0]


class ClipEmbedder:
    name = "clip"

    def __init__(self, model: str = "clip-ViT-B-32") -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(model)
        self.model_name = model
        self.dim = self.model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, show_progress_bar=False)

    def embed_query(self, text: str) -> np.ndarray:
        return self.model.encode([text], show_progress_bar=False)[0]

    def embed_image(self, image_path: str) -> np.ndarray:
        from PIL import Image

        image = Image.open(image_path)
        return self.model.encode([image], show_progress_bar=False)[0]


EMBEDDERS = {
    "sentence-transformer": SentenceTransformerEmbedder,
    "clip": ClipEmbedder,
}


def make_embedder(config: dict[str, Any]) -> Embedder:
    etype = config.get("type", "sentence-transformer")
    params = {k: v for k, v in config.items() if k != "type"}
    if etype not in EMBEDDERS:
        raise ValueError(f"Unknown embedder type: {etype}")
    return EMBEDDERS[etype](**params)


def vector_literal(embedding: np.ndarray) -> str:
    """Serialize a float vector as a pgvector literal string."""
    values = ", ".join(f"{v:.6f}" for v in embedding)
    return f"[{values}]"
