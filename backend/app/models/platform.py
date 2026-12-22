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
    SmallInteger,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from app.models import Base
from app.models.checks import JOB_ERROR_SHAPE_CHECK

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
    Column("error", JSONB),
    Column("dedupe_key", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("user_id", UUID(as_uuid=True)),
    Column("result", JSONB),
    PrimaryKeyConstraint("id", name="jobs_pkey"),
    UniqueConstraint("id", "user_id", name="jobs_id_user_id_key"),
    CheckConstraint("kind <> ''", name="jobs_kind_check"),
    CheckConstraint("jsonb_typeof(payload) = 'object'", name="jobs_payload_check"),
    CheckConstraint(
        "state IN ('pending', 'running', 'succeeded', 'failed', 'dead', 'cancelled')",
        name="jobs_state_check",
    ),
    CheckConstraint("attempts >= 0", name="jobs_attempts_check"),
    CheckConstraint("max_attempts >= 1", name="jobs_max_attempts_check"),
    CheckConstraint(JOB_ERROR_SHAPE_CHECK, name="jobs_error_check"),
)

job_requests = Table(
    "job_requests",
    Base,
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("verb", Text, nullable=False),
    Column("resource_id", UUID(as_uuid=True), nullable=False),
    Column("idempotency_key", Text, nullable=False),
    Column("request_digest", Text, nullable=False),
    Column("response_status", SmallInteger, nullable=False),
    Column("response", JSONB, nullable=False),
    Column("job_id", BigInteger, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=text("now()")),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    PrimaryKeyConstraint(
        "user_id", "verb", "resource_id", "idempotency_key", name="job_requests_pkey"
    ),
    ForeignKeyConstraint(
        ["user_id", "job_id"],
        ["jobs.user_id", "jobs.id"],
        name="job_requests_user_id_job_id_fkey",
        ondelete="CASCADE",
    ),
    CheckConstraint("verb <> ''", name="job_requests_verb_check"),
    CheckConstraint(
        "char_length(idempotency_key) BETWEEN 1 AND 128",
        name="job_requests_idempotency_key_check",
    ),
    CheckConstraint("request_digest ~ '^[0-9a-f]{64}$'", name="job_requests_request_digest_check"),
    CheckConstraint(
        "response_status >= 200 AND response_status <= 299",
        name="job_requests_response_status_check",
    ),
    CheckConstraint("jsonb_typeof(response) = 'object'", name="job_requests_response_check"),
    CheckConstraint("expires_at > created_at", name="job_requests_expires_check"),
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
Index("job_requests_user_job_idx", job_requests.c.user_id, job_requests.c.job_id)
