from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKeyConstraint,
    Identity,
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
from app.models.checks import REASON_SHAPE_CHECK, REASONS_SHAPE_CHECK

editions = Table(
    "editions",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("number", Integer, nullable=False),
    Column("local_date", Date, nullable=False),
    Column("composed_at", DateTime(timezone=True), nullable=False),
    Column("trigger", Text, nullable=False),
    Column("scheduled_slot", DateTime(timezone=True)),
    Column("style_snapshot", JSONB, nullable=False),
    Column("source_snapshot", JSONB, nullable=False),
    Column("composition_plan", JSONB, nullable=False),
    Column("composition_version", Text, nullable=False),
    Column("plan_schema_version", SmallInteger, nullable=False),
    Column("renderer_version", Text, nullable=False),
    Column("artifact_manifest", JSONB, nullable=False),
    Column("replay_recipe", JSONB(none_as_null=True)),
    Column("cut_window_count", Integer, nullable=False, server_default=text("0")),
    Column("cut_seen_count", Integer, nullable=False, server_default=text("0")),
    Column("page_count", Integer, nullable=False),
    Column("notes", JSONB),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="editions_pkey"),
    UniqueConstraint("id", "user_id", name="editions_id_user_id_key"),
    UniqueConstraint("id", "paper_id", "user_id", name="editions_id_paper_id_user_id_key"),
    UniqueConstraint("paper_id", "number", name="editions_paper_id_number_key"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="editions_paper_id_user_fkey",
        ondelete="RESTRICT",
    ),
    CheckConstraint("number >= 1", name="editions_number_check"),
    CheckConstraint("trigger IN ('schedule', 'manual', 'catchup')", name="editions_trigger_check"),
    CheckConstraint(
        "jsonb_typeof(style_snapshot) = 'object'", name="editions_style_snapshot_check"
    ),
    CheckConstraint(
        "jsonb_typeof(source_snapshot) = 'object'", name="editions_source_snapshot_check"
    ),
    CheckConstraint(
        "jsonb_typeof(composition_plan) = 'object'", name="editions_composition_plan_check"
    ),
    CheckConstraint("plan_schema_version >= 1", name="editions_plan_schema_version_check"),
    CheckConstraint(
        "jsonb_typeof(artifact_manifest) = 'object'", name="editions_artifact_manifest_check"
    ),
    CheckConstraint(
        "replay_recipe IS NULL OR jsonb_typeof(replay_recipe) = 'object'",
        name="editions_replay_recipe_check",
    ),
    CheckConstraint("cut_window_count >= 0", name="editions_cut_window_check"),
    CheckConstraint("cut_seen_count >= 0", name="editions_cut_seen_check"),
    CheckConstraint("page_count >= 1", name="editions_page_count_positive"),
)

edition_items = Table(
    "edition_items",
    Base,
    Column("id", BigInteger, Identity(), primary_key=True, nullable=False),
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("rundown_group", Text, nullable=False),
    Column("position", Integer, nullable=False),
    Column("item_version_id", UUID(as_uuid=True), nullable=False),
    Column("reasons", JSONB, nullable=False),
    PrimaryKeyConstraint("id", name="edition_items_pkey"),
    UniqueConstraint(
        "edition_id", "item_version_id", name="edition_items_edition_id_item_version_id_key"
    ),
    UniqueConstraint(
        "edition_id",
        "rundown_group",
        "position",
        name="edition_items_edition_id_rundown_group_position_key",
    ),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="edition_items_edition_id_user_fkey",
        ondelete="RESTRICT",
    ),
    ForeignKeyConstraint(
        ["item_version_id", "user_id"],
        ["item_versions.id", "item_versions.user_id"],
        name="edition_items_item_version_id_user_fkey",
        ondelete="RESTRICT",
    ),
    CheckConstraint("position >= 0", name="edition_items_position_check"),
    CheckConstraint(REASONS_SHAPE_CHECK, name="edition_items_reasons_check"),
)

edition_cuts = Table(
    "edition_cuts",
    Base,
    Column("id", BigInteger, Identity(), primary_key=True, nullable=False),
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("rundown_group", Text, nullable=False),
    Column("item_version_id", UUID(as_uuid=True)),
    Column("source_id", UUID(as_uuid=True)),
    Column("title_snapshot", Text),
    Column("url_snapshot", Text),
    Column("reasons", JSONB, nullable=False),
    PrimaryKeyConstraint("id", name="edition_cuts_pkey"),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="edition_cuts_edition_id_user_fkey",
        ondelete="RESTRICT",
    ),
    ForeignKeyConstraint(
        ["item_version_id", "user_id"],
        ["item_versions.id", "item_versions.user_id"],
        name="edition_cuts_item_version_id_user_fkey",
        ondelete="SET NULL (item_version_id)",
    ),
    ForeignKeyConstraint(
        ["source_id", "user_id"],
        ["sources.id", "sources.user_id"],
        name="edition_cuts_source_id_user_fkey",
        ondelete="SET NULL (source_id)",
    ),
    CheckConstraint(REASONS_SHAPE_CHECK, name="edition_cuts_reasons_check"),
)

edition_page_plans = Table(
    "edition_page_plans",
    Base,
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("frame_id", Text, nullable=False),
    Column("page_plan", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("edition_id", "frame_id", name="edition_page_plans_pkey"),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="edition_page_plans_edition_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint(
        "jsonb_typeof(page_plan) = 'object'", name="edition_page_plans_page_plan_check"
    ),
)

edition_plan_wire = Table(
    "edition_plan_wire",
    Base,
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("frame_id", Text, nullable=False),
    Column("page_n", SmallInteger, nullable=False),
    Column("gzip", LargeBinary(), nullable=False),
    Column("etag", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("edition_id", "frame_id", "page_n", name="edition_plan_wire_pkey"),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="edition_plan_wire_edition_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("page_n >= 0", name="edition_plan_wire_page_n_check"),
    CheckConstraint("octet_length(gzip) > 0", name="edition_plan_wire_gzip_check"),
    CheckConstraint("etag <> ''", name="edition_plan_wire_etag_check"),
)

edition_pictures = Table(
    "edition_pictures",
    Base,
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("digest", Text, nullable=False),
    Column("source_digest", Text, nullable=False),
    Column("input_digest", Text, nullable=False),
    Column("transform", Text, nullable=False),
    Column("source_transform", Text),
    Column("source_url", Text, nullable=False),
    Column("credit", Text),
    Column("media_type", Text, nullable=False),
    Column("width_px", Integer, nullable=False),
    Column("height_px", Integer, nullable=False),
    Column("bytes", LargeBinary(), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("edition_id", "digest", name="edition_pictures_pkey"),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="edition_pictures_edition_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("digest ~ '^[0-9a-f]{64}$'", name="edition_pictures_digest_check"),
    CheckConstraint(
        "source_digest ~ '^[0-9a-f]{64}$'", name="edition_pictures_source_digest_check"
    ),
    CheckConstraint("input_digest ~ '^[0-9a-f]{64}$'", name="edition_pictures_input_digest_check"),
    CheckConstraint("transform <> ''", name="edition_pictures_transform_check"),
    CheckConstraint("media_type = 'image/webp'", name="edition_pictures_media_type_check"),
    CheckConstraint("width_px > 0 AND height_px > 0", name="edition_pictures_size_check"),
    CheckConstraint("octet_length(bytes) > 0", name="edition_pictures_bytes_check"),
    CheckConstraint("source_url <> ''", name="edition_pictures_source_url_check"),
)

publication_requests = Table(
    "publication_requests",
    Base,
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("request_key", Text, nullable=False),
    Column("edition_id", UUID(as_uuid=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("user_id", "paper_id", "request_key", name="publication_requests_pkey"),
    UniqueConstraint("edition_id", name="publication_requests_edition_uq"),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="publication_requests_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["edition_id", "paper_id", "user_id"],
        ["editions.id", "editions.paper_id", "editions.user_id"],
        name="publication_requests_edition_id_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("request_key <> ''", name="publication_requests_request_key_check"),
)

qualifications = Table(
    "qualifications",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("paper_id", UUID(as_uuid=True), nullable=False),
    Column("source_id", UUID(as_uuid=True), nullable=False),
    Column("item_id", UUID(as_uuid=True), nullable=False),
    Column("item_version_id", UUID(as_uuid=True), nullable=False),
    Column("evidence_key", Text, nullable=False),
    Column("edition_id", UUID(as_uuid=True)),
    Column("decided_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="qualifications_pkey"),
    UniqueConstraint("id", "user_id", name="qualifications_id_user_uq"),
    UniqueConstraint(
        "user_id",
        "paper_id",
        "item_version_id",
        "evidence_key",
        name="qualifications_evidence_uq",
    ),
    ForeignKeyConstraint(
        ["paper_id", "user_id"],
        ["papers.id", "papers.user_id"],
        name="qualifications_paper_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["source_id", "user_id"],
        ["sources.id", "sources.user_id"],
        name="qualifications_source_id_user_fkey",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["item_id", "source_id", "user_id"],
        ["items.id", "items.source_id", "items.user_id"],
        name="qualifications_item_id_source_id_user_fkey",
        ondelete="RESTRICT",
    ),
    ForeignKeyConstraint(
        ["item_version_id", "item_id", "user_id"],
        ["item_versions.id", "item_versions.item_id", "item_versions.user_id"],
        name="qualifications_item_version_id_item_id_user_fkey",
        ondelete="RESTRICT",
    ),
    ForeignKeyConstraint(
        ["edition_id", "user_id"],
        ["editions.id", "editions.user_id"],
        name="qualifications_edition_id_user_fkey",
        ondelete="SET NULL (edition_id)",
    ),
    CheckConstraint("evidence_key <> ''", name="qualifications_evidence_key_nonempty"),
)

qualification_matches = Table(
    "qualification_matches",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("qualification_id", UUID(as_uuid=True), nullable=False),
    Column("rule_key", Text, nullable=False),
    Column("reason", JSONB, nullable=False),
    PrimaryKeyConstraint("id", name="qualification_matches_pkey"),
    UniqueConstraint("qualification_id", "rule_key", name="qualification_matches_rule_uq"),
    ForeignKeyConstraint(
        ["qualification_id", "user_id"],
        ["qualifications.id", "qualifications.user_id"],
        name="qualification_matches_qualification_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("rule_key <> ''", name="qualification_matches_rule_key_nonempty"),
    CheckConstraint(REASON_SHAPE_CHECK, name="qualification_matches_reason_shape"),
)


Index(
    "editions_list_idx",
    editions.c.paper_id,
    editions.c.user_id,
    desc(editions.c.composed_at),
    desc(editions.c.id),
)
Index("editions_paper_date_idx", editions.c.paper_id, desc(editions.c.local_date))
Index("editions_user_id_idx", editions.c.user_id)
Index("edition_items_version_user_idx", edition_items.c.item_version_id, edition_items.c.user_id)
Index("edition_items_user_id_idx", edition_items.c.user_id)
Index("edition_cuts_edition_user_idx", edition_cuts.c.edition_id, edition_cuts.c.user_id)
Index(
    "edition_cuts_item_version_user_idx",
    edition_cuts.c.item_version_id,
    edition_cuts.c.user_id,
    postgresql_where=text("item_version_id IS NOT NULL"),
)
Index(
    "edition_cuts_source_user_idx",
    edition_cuts.c.source_id,
    edition_cuts.c.user_id,
    postgresql_where=text("source_id IS NOT NULL"),
)
Index("edition_cuts_user_id_idx", edition_cuts.c.user_id)
Index("idx_edition_page_plans_user", edition_page_plans.c.user_id, edition_page_plans.c.edition_id)
Index("idx_edition_plan_wire_user", edition_plan_wire.c.user_id, edition_plan_wire.c.edition_id)
Index("idx_edition_pictures_user", edition_pictures.c.user_id, edition_pictures.c.edition_id)
Index(
    "publication_requests_paper_user_idx",
    publication_requests.c.paper_id,
    publication_requests.c.user_id,
)
Index("qualifications_edition_user_idx", qualifications.c.edition_id, qualifications.c.user_id)
Index("qualifications_paper_user_idx", qualifications.c.paper_id, qualifications.c.user_id)
Index("qualifications_user_id_idx", qualifications.c.user_id)
Index("qualification_matches_user_id_idx", qualification_matches.c.user_id)
