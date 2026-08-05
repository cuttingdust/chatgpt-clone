"""Cross-dialect SQLAlchemy types."""

from __future__ import annotations

from pgvector.sqlalchemy import Vector
from sqlalchemy import JSON, Text
from sqlalchemy.types import TypeDecorator

EMBEDDING_DIMENSION = 1024


class EmbeddingVector(TypeDecorator):
    """pgvector on PostgreSQL; JSON float list on SQLite (tests)."""

    impl = Text
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(EMBEDDING_DIMENSION))
        return dialect.type_descriptor(JSON())
