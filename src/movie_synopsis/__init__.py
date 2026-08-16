"""movie_synopsis: a PGlite-backed RAG engine for searching movie synopses.

Public surface:

- :class:`movie_synopsis.db.PgDb` -- owns the PGlite Node sidecar and a shared psycopg connection.
- :class:`movie_synopsis.engine.CorpusStore` -- high-level search / stats / corpus facade.
- :func:`movie_synopsis.ingest.ingest_corpus` -- load, chunk, embed, and store a corpus.
- :func:`movie_synopsis.schema.ensure_schema` -- create the relational schema.
"""

from .db import DEFAULT_DATA_DIR, PgDb
from .engine import CorpusStore
from .schema import ensure_schema

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_DATA_DIR",
    "CorpusStore",
    "PgDb",
    "__version__",
    "ensure_schema",
]
