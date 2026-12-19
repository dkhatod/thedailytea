"""Read-only projection of stored versions; migrations own the schema (ADR-0027)."""

from sqlalchemy import UUID, BigInteger, Column, DateTime, Table, Text
from sqlalchemy.dialects.postgresql import JSONB

from app.models import Base

item_versions = Table(
    "item_versions",
    Base,
    Column("id", UUID(), primary_key=True),
    Column("user_id", UUID(), nullable=False),
    Column("item_id", UUID(), nullable=False),
    Column("type", Text(), nullable=False),
    Column("title", Text()),
    Column("url", Text()),
    Column("published_at", DateTime(timezone=True)),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    Column("payload", JSONB(), nullable=False),
    Column("revision", BigInteger(), nullable=False),
)
