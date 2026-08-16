"""Corpus configuration model and the default movies corpus definition."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CorpusConfig:
    name: str
    loader: dict[str, Any]
    fields: dict[str, Any]
    chunker: dict[str, Any] = field(default_factory=dict)
    embedder: dict[str, Any] = field(default_factory=dict)
    language: str = "english"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CorpusConfig:
        return cls(
            name=data["name"],
            loader=data["loader"],
            fields=data["fields"],
            chunker=data.get("chunker", {}),
            embedder=data.get("embedder", {}),
            language=data.get("language", "english"),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> CorpusConfig:
        with open(path) as f:
            return cls.from_dict(json.load(f))


def default_movies_config(data_path: str | Path) -> CorpusConfig:
    return CorpusConfig.from_dict(
        {
            "name": "movies",
            "loader": {
                "type": "json",
                "source": str(data_path),
                "records_key": "movies",
            },
            "fields": {
                "id": "id",
                "title": "title",
                "content": "description",
                "metadata": ["id"],
            },
            "chunker": {"type": "semantic", "max_chunk_size": 4, "overlap": 0},
            "embedder": {"type": "sentence-transformer", "model": "all-MiniLM-L6-v2"},
            "language": "english",
        }
    )
