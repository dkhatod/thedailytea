from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Computed,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    PrimaryKeyConstraint,
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    desc,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base

items = Table(
    "items",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("source_id", UUID(as_uuid=True), nullable=False),
    Column("external_id", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="items_pkey"),
    UniqueConstraint("id", "user_id", name="items_id_user_id_key"),
    UniqueConstraint("source_id", "external_id", name="items_source_id_external_id_key"),
    UniqueConstraint("id", "source_id", "user_id", name="items_id_source_user_uq"),
    ForeignKeyConstraint(
        ["source_id", "user_id"],
        ["sources.id", "sources.user_id"],
        name="items_source_id_user_fkey",
        ondelete="RESTRICT",
    ),
    CheckConstraint("external_id <> ''", name="items_external_id_check"),
)

item_versions = Table(
    "item_versions",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("item_id", UUID(as_uuid=True), nullable=False),
    Column("type", Text, nullable=False),
    Column("schema_version", Integer, nullable=False),
    Column("title", Text),
    Column("url", Text),
    Column("canonical_url", Text),
    Column("canonical_url_version", SmallInteger),
    Column("published_at", DateTime(timezone=True)),
    Column("payload", JSONB, nullable=False),
    Column("content_hash", LargeBinary(), nullable=False),
    Column("content_hash_version", SmallInteger, nullable=False),
    Column("fetched_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("revision", BigInteger, nullable=False),
    Column("source_run_id", BigInteger),
    Column(
        "search_text",
        Text,
        Computed("item_version_search_text(title, payload)", persisted=True),
        nullable=False,
    ),
    PrimaryKeyConstraint("id", name="item_versions_pkey"),
    UniqueConstraint("id", "user_id", name="item_versions_id_user_id_key"),
    UniqueConstraint("item_id", "revision", name="item_versions_item_revision_uq"),
    UniqueConstraint("id", "item_id", "user_id", name="item_versions_id_item_user_uq"),
    ForeignKeyConstraint(
        ["item_id", "user_id"],
        ["items.id", "items.user_id"],
        name="item_versions_item_id_user_fkey",
        ondelete="RESTRICT",
    ),
    ForeignKeyConstraint(
        ["source_run_id", "user_id"],
        ["source_runs.id", "source_runs.user_id"],
        name="item_versions_source_run_id_user_fkey",
        ondelete="SET NULL (source_run_id)",
    ),
    CheckConstraint("type <> ''", name="item_versions_type_check"),
    CheckConstraint("schema_version >= 1", name="item_versions_schema_version_check"),
    CheckConstraint(
        "(canonical_url IS NULL) = (canonical_url_version IS NULL)",
        name="item_versions_canonical_version_pairing",
    ),
    CheckConstraint("jsonb_typeof(payload) = 'object'", name="item_versions_payload_check"),
    CheckConstraint("content_hash_version >= 1", name="item_versions_hash_version_check"),
    CheckConstraint(
        "octet_length(content_hash) = 32", name="item_versions_content_hash_length_check"
    ),
    CheckConstraint("revision >= 1", name="item_versions_revision_check"),
)


Index("items_source_created_idx", items.c.source_id, desc(items.c.created_at))
Index("items_user_id_idx", items.c.user_id)
Index(
    "items_user_created_idx",
    items.c.user_id,
    desc(items.c.created_at),
    desc(items.c.id),
)
Index("item_versions_user_id_idx", item_versions.c.user_id)
Index(
    "item_versions_search_text_trgm_idx",
    item_versions.c.search_text,
    postgresql_using="gin",
    postgresql_ops={"search_text": "gin_trgm_ops"},
)
Index(
    "item_versions_uid_canonical_idx",
    item_versions.c.user_id,
    item_versions.c.canonical_url,
    postgresql_where=text("canonical_url IS NOT NULL"),
)
Index(
    "item_versions_source_run_idx",
    item_versions.c.source_run_id,
    item_versions.c.user_id,
    postgresql_where=text("source_run_id IS NOT NULL"),
)
