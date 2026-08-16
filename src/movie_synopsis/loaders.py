"""Record loaders (json / jsonl / csv) and normalized-record utilities."""

from __future__ import annotations

import csv
import hashlib
import json
from collections.abc import Iterator
from typing import Any

from .config import CorpusConfig


def load_records(config: CorpusConfig) -> Iterator[dict[str, Any]]:
    """Yield raw records from the configured source."""
    loader = config.loader
    ltype = loader.get("type", "json")
    source = loader.get("source")
    if ltype == "json":
        with open(source) as f:
            data = json.load(f)
        records = data.get(loader.get("records_key", ""), data)
        if isinstance(records, dict):
            records = list(records.values())
        yield from records
    elif ltype == "jsonl":
        with open(source) as f:
            for line in f:
                line = line.strip()
                if line:
                    yield json.loads(line)
    elif ltype == "csv":
        with open(source, newline="") as f:
            yield from csv.DictReader(f)
    else:
        raise ValueError(f"Unknown loader type: {ltype}")


def normalize_record(config: CorpusConfig, record: dict[str, Any]) -> dict[str, Any]:
    """Map an arbitrary record into (external_id, title, content, metadata)."""
    fields = config.fields
    external_id = record.get(fields.get("id", ""))
    title = str(record.get(fields.get("title", ""), "") or "")
    content = str(record.get(fields.get("content", ""), "") or "")
    metadata = {str(key): record.get(key) for key in fields.get("metadata", []) if key in record}
    return {
        "external_id": str(external_id) if external_id is not None else None,
        "title": title,
        "content": content,
        "metadata": metadata,
    }


def source_hash(record: dict[str, Any]) -> str:
    """Stable hash of a normalized record for idempotent ingest."""
    canonical = json.dumps(record, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
