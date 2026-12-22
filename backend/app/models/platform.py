from __future__ import annotations

from sqlalchemy import (
    BigInteger,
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
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base

jobs = Table(
    "jobs",
    Base,
    Column("id", BigInteger, Identity(), primary_key=True, nullable=False),
    Column("kind", Text, nullable=False),
    Column("payload", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    Column("state", Text, nullable=False, server_default=text("'pending'")),
    Column("run_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("attempts", Integer, nullable=False, server_default=text("0")),
    Column("max_attempts", Integer, nullable=False, server_default=text("5")),
    Column("locked_by", Text),
    Column("locked_at", DateTime(timezone=True)),
    Column("last_error", Text),
    Column("dedupe_key", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("user_id", UUID(as_uuid=True)),
    Column("result", JSONB),
    PrimaryKeyConstraint("id", name="jobs_pkey"),
    CheckConstraint("kind <> ''", name="jobs_kind_check"),
    CheckConstraint("jsonb_typeof(payload) = 'object'", name="jobs_payload_check"),
    CheckConstraint(
        "state IN ('pending', 'running', 'succeeded', 'failed', 'dead', 'cancelled')",
        name="jobs_state_check",
    ),
    CheckConstraint("attempts >= 0", name="jobs_attempts_check"),
    CheckConstraint("max_attempts >= 1", name="jobs_max_attempts_check"),
)

worker_heartbeat = Table(
    "worker_heartbeat",
    Base,
    Column("worker_id", Text, primary_key=True, nullable=False),
    Column("last_beat_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("info", JSONB, nullable=False, server_default=text("'{}'::jsonb")),
    CheckConstraint("jsonb_typeof(info) = 'object'", name="worker_heartbeat_info_check"),
)

instance_settings = Table(
    "instance_settings",
    Base,
    Column("key", Text, primary_key=True, nullable=False),
    Column("value", JSONB, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
)

instance_secrets = Table(
    "instance_secrets",
    Base,
    Column("name", Text, primary_key=True, nullable=False),
    Column("payload", LargeBinary(), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_by", UUID(as_uuid=True)),
    ForeignKeyConstraint(
        ["updated_by"], ["users.id"], name="instance_secrets_updated_by_fkey", ondelete="SET NULL"
    ),
    CheckConstraint("octet_length(payload) > 0", name="instance_secrets_payload_present"),
)


Index(
    "jobs_dedupe_active_uq",
    jobs.c.dedupe_key,
    unique=True,
    postgresql_where=text("state IN ('pending', 'running') AND dedupe_key IS NOT NULL"),
)
Index(
    "jobs_pending_run_at_idx", jobs.c.run_at, jobs.c.id, postgresql_where=text("state = 'pending'")
)
Index("jobs_stale_running_idx", jobs.c.locked_at, postgresql_where=text("state = 'running'"))
Index("jobs_user_id_idx", jobs.c.user_id, postgresql_where=text("user_id IS NOT NULL"))
