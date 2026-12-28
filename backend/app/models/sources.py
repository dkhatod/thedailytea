from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    LargeBinary,
    PrimaryKeyConstraint,
    Table,
    Text,
    UniqueConstraint,
    desc,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID

from app.models import Base

sources = Table(
    "sources",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("plugin_id", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("config", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("secrets_encrypted", LargeBinary()),
    Column("tags", ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    Column("enabled", Boolean, nullable=False, server_default=text("true")),
    Column("removed_at", DateTime(timezone=True)),
    Column("config_hash", Text, nullable=False),
    Column("stated_name", Text),
    Column("display_alias", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="sources_pkey"),
    UniqueConstraint("id", "user_id", name="sources_id_user_id_key"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="sources_user_id_fkey", ondelete="RESTRICT"
    ),
    CheckConstraint("jsonb_typeof(config) = 'object'", name="sources_config_check"),
    CheckConstraint("name <> ''", name="sources_name_check"),
    CheckConstraint(
        "stated_name IS NULL OR btrim(stated_name) <> ''", name="sources_stated_name_nonempty"
    ),
    CheckConstraint(
        "display_alias IS NULL OR (btrim(display_alias) <> '' AND length(display_alias) <= 60)",
        name="sources_display_alias_len",
    ),
)

source_state = Table(
    "source_state",
    Base,
    Column("source_id", UUID(as_uuid=True), primary_key=True, nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("health", Text, nullable=False, server_default=text("'unknown'")),
    Column("consecutive_failures", Integer, nullable=False, server_default=text("0")),
    Column("next_fetch_at", DateTime(timezone=True)),
    Column("state", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    ForeignKeyConstraint(
        ["source_id", "user_id"],
        ["sources.id", "sources.user_id"],
        name="source_state_source_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("consecutive_failures >= 0", name="source_state_failures_check"),
    CheckConstraint(
        "health IN ('unknown', 'ok', 'degraded', 'failed')", name="source_state_health_check"
    ),
    CheckConstraint("jsonb_typeof(state) = 'object'", name="source_state_state_check"),
)

source_runs = Table(
    "source_runs",
    Base,
    Column("id", BigInteger, Identity(), primary_key=True, nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("source_id", UUID(as_uuid=True), nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("status", Text, nullable=False),
    Column("error_code", Text),
    Column("error_detail", Text),
    Column("items_seen", Integer, nullable=False, server_default=text("0")),
    Column("items_new", Integer, nullable=False, server_default=text("0")),
    Column("items_invalid", Integer, nullable=False, server_default=text("0")),
    Column("duration_ms", Integer),
    Column("fetch_policy", Text, nullable=False, server_default=text("'stealth'")),
    Column("policy_reason", JSONB),
    UniqueConstraint("id", "user_id", name="source_runs_id_user_uq"),
    ForeignKeyConstraint(
        ["source_id", "user_id"],
        ["sources.id", "sources.user_id"],
        name="source_runs_source_id_user_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint(
        "items_seen >= 0 AND items_new >= 0 AND items_invalid >= 0",
        name="source_runs_counters_check",
    ),
    CheckConstraint("duration_ms IS NULL OR duration_ms >= 0", name="source_runs_duration_check"),
    CheckConstraint(
        "(status = 'running') = (finished_at IS NULL)", name="source_runs_finished_check"
    ),
    CheckConstraint(
        "status IN ('running', 'ok', 'partial', 'failed')", name="source_runs_status_check"
    ),
    CheckConstraint("fetch_policy IN ('safe', 'stealth')", name="source_runs_fetch_policy_known"),
    CheckConstraint(
        "policy_reason IS NULL OR jsonb_typeof(policy_reason) = 'object'",
        name="source_runs_policy_reason_object",
    ),
)

connections = Table(
    "connections",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("provider", Text, nullable=False),
    Column("external_account_id", Text, nullable=False),
    Column("display_name", Text, nullable=False, server_default=text("''")),
    Column("scopes", ARRAY(Text), nullable=False, server_default=text("'{}'::text[]")),
    Column("refresh_token_encrypted", LargeBinary()),
    Column("access_token_encrypted", LargeBinary()),
    Column("access_expires_at", DateTime(timezone=True)),
    Column("status", Text, nullable=False, server_default=text("'connected'")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="connections_pkey"),
    UniqueConstraint("user_id", "provider", "external_account_id", name="connections_account_key"),
    UniqueConstraint("id", "user_id", name="connections_id_user_id_key"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="connections_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("provider = 'spotify'", name="connections_provider_known"),
    CheckConstraint("status IN ('connected', 'needs_reconnect')", name="connections_status_known"),
)

connection_states = Table(
    "connection_states",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("provider", Text, nullable=False),
    Column("state_hash", Text, nullable=False),
    Column("code_verifier_encrypted", LargeBinary(), nullable=False),
    Column("return_to", Text, nullable=False, server_default=text("'/sources'")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("used_at", DateTime(timezone=True)),
    PrimaryKeyConstraint("id", name="connection_states_pkey"),
    UniqueConstraint("state_hash", name="connection_states_state_hash_key"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="connection_states_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("provider = 'spotify'", name="connection_states_provider_known"),
    CheckConstraint("left(return_to, 1) = '/'", name="connection_states_return_to_local"),
)

recipes = Table(
    "recipes",
    Base,
    Column(
        "id",
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        nullable=False,
    ),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("name", Text, nullable=False),
    Column("recipe", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    PrimaryKeyConstraint("id", name="recipes_pkey"),
    UniqueConstraint("user_id", "name", name="recipes_user_id_name_key"),
    ForeignKeyConstraint(
        ["user_id"], ["users.id"], name="recipes_user_id_fkey", ondelete="CASCADE"
    ),
    CheckConstraint("name <> ''", name="recipes_name_present"),
    CheckConstraint("jsonb_typeof(recipe) = 'object'", name="recipes_recipe_object"),
)


Index("sources_user_id_idx", sources.c.user_id)
Index("sources_user_name_idx", sources.c.user_id, func.lower(sources.c.name), sources.c.id)
Index(
    "sources_config_hash_uq",
    sources.c.user_id,
    sources.c.plugin_id,
    sources.c.config_hash,
    unique=True,
)
Index(
    "source_state_due_idx",
    source_state.c.next_fetch_at,
    postgresql_where=text("next_fetch_at IS NOT NULL"),
)
Index("source_state_user_id_idx", source_state.c.user_id)
Index("source_runs_source_started_idx", source_runs.c.source_id, desc(source_runs.c.started_at))
Index("source_runs_user_id_idx", source_runs.c.user_id)
Index("connection_states_expires_at_idx", connection_states.c.expires_at)
Index("recipes_user_id_created_idx", recipes.c.user_id, recipes.c.created_at)
