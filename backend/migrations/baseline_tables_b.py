from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pgsql

_JOB_ERROR_CHECK = (
    "error IS NULL OR ("
    "jsonb_typeof(error) = 'object' AND error ? 'code' AND error ? 'category' "
    "AND error ? 'retryable' AND jsonb_typeof(error->'code') = 'string' "
    "AND btrim(error->>'code') <> '' AND jsonb_typeof(error->'category') = 'string' "
    "AND error->>'category' IN ('validation', 'auth', 'forbidden', 'not_found', "
    "'conflict', 'precondition', 'gone', 'rate_limit', 'dependency', 'internal', "
    "'cancelled', 'unavailable') "
    "AND jsonb_typeof(error->'retryable') = 'boolean' AND ("
    "NOT error ? 'reason' OR (jsonb_typeof(error->'reason') = 'object' "
    "AND error->'reason' ? 'kind' AND error->'reason' ? 'code' "
    "AND error->'reason' ? 'params' "
    "AND jsonb_typeof(error->'reason'->'kind') = 'string' "
    "AND jsonb_typeof(error->'reason'->'code') = 'string')))"
)


def upgrade() -> None:
    op.create_table(
        "edition_cuts",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False, primary_key=True),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("rundown_group", sa.Text(), nullable=False),
        sa.Column("item_version_id", sa.Uuid()),
        sa.Column("source_id", sa.Uuid()),
        sa.Column("title_snapshot", sa.Text()),
        sa.Column("url_snapshot", sa.Text()),
        sa.Column("reasons", pgsql.JSONB(), nullable=False),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_cuts_edition_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(reasons) = 'array' AND jsonb_array_length(reasons) > 0 AND NOT "
            "jsonb_path_exists(reasons, '$[*] ? ( !exists(@.kind) || !exists(@.code) || "
            '!exists(@.params) || @.kind.type() != "string" || @.code.type() != "string" '
            ")')",
            name="edition_cuts_reasons_check",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="edition_cuts_source_id_user_fkey",
            ondelete="SET NULL (source_id)",
        ),
        sa.ForeignKeyConstraint(
            ["item_version_id", "user_id"],
            ["item_versions.id", "item_versions.user_id"],
            name="edition_cuts_item_version_id_user_fkey",
            ondelete="SET NULL (item_version_id)",
        ),
        sa.PrimaryKeyConstraint("id", name="edition_cuts_pkey"),
    )

    op.create_table(
        "edition_page_plans",
        sa.Column("edition_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("frame_id", sa.Text(), nullable=False, primary_key=True),
        sa.Column("page_plan", pgsql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(page_plan) = 'object'", name="edition_page_plans_page_plan_check"
        ),
        sa.PrimaryKeyConstraint("edition_id", "frame_id", name="edition_page_plans_pkey"),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_page_plans_edition_id_user_fkey",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "edition_plan_wire",
        sa.Column("edition_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("frame_id", sa.Text(), nullable=False, primary_key=True),
        sa.Column("page_n", sa.SmallInteger(), nullable=False, primary_key=True),
        sa.Column("gzip", sa.LargeBinary(), nullable=False),
        sa.Column("etag", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("octet_length(gzip) > 0", name="edition_plan_wire_gzip_check"),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_plan_wire_edition_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("edition_id", "frame_id", "page_n", name="edition_plan_wire_pkey"),
        sa.CheckConstraint("etag <> ''", name="edition_plan_wire_etag_check"),
        sa.CheckConstraint("page_n >= 0", name="edition_plan_wire_page_n_check"),
    )

    op.create_table(
        "publication_requests",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("paper_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("request_key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.UniqueConstraint("edition_id", name="publication_requests_edition_uq"),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="publication_requests_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("request_key <> ''", name="publication_requests_request_key_check"),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="publication_requests_edition_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id", "paper_id", "request_key", name="publication_requests_pkey"
        ),
    )

    op.create_table(
        "qualifications",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("paper_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("item_version_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_key", sa.Text(), nullable=False),
        sa.Column("edition_id", sa.Uuid()),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("evidence_key <> ''", name="qualifications_evidence_key_nonempty"),
        sa.ForeignKeyConstraint(
            ["item_version_id", "item_id", "user_id"],
            ["item_versions.id", "item_versions.item_id", "item_versions.user_id"],
            name="qualifications_item_version_id_item_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="qualifications_source_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "user_id",
            "paper_id",
            "item_version_id",
            "evidence_key",
            name="qualifications_evidence_uq",
        ),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="qualifications_edition_id_user_fkey",
            ondelete="SET NULL (edition_id)",
        ),
        sa.ForeignKeyConstraint(
            ["item_id", "source_id", "user_id"],
            ["items.id", "items.source_id", "items.user_id"],
            name="qualifications_item_id_source_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="qualifications_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="qualifications_pkey"),
        sa.UniqueConstraint("id", "user_id", name="qualifications_id_user_uq"),
    )

    op.create_table(
        "qualification_matches",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("qualification_id", sa.Uuid(), nullable=False),
        sa.Column("rule_key", sa.Text(), nullable=False),
        sa.Column("reason", pgsql.JSONB(), nullable=False),
        sa.CheckConstraint("rule_key <> ''", name="qualification_matches_rule_key_nonempty"),
        sa.UniqueConstraint("qualification_id", "rule_key", name="qualification_matches_rule_uq"),
        sa.PrimaryKeyConstraint("id", name="qualification_matches_pkey"),
        sa.ForeignKeyConstraint(
            ["qualification_id", "user_id"],
            ["qualifications.id", "qualifications.user_id"],
            name="qualification_matches_qualification_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(reason) = 'object' AND reason ? 'kind' AND reason ? 'code' AND "
            "reason ? 'params' AND jsonb_typeof(reason->'kind') = 'string' AND "
            "jsonb_typeof(reason->'code') = 'string'",
            name="qualification_matches_reason_shape",
        ),
    )

    op.create_table(
        "item_reads",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("edition_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("item_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("seen_at", sa.DateTime(timezone=True)),
        sa.Column("passed_at", sa.DateTime(timezone=True)),
        sa.Column("depth_bp", sa.SmallInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("depth_bp >= 0 AND depth_bp <= 10000", name="item_reads_depth_check"),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="item_reads_edition_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "read_at IS NOT NULL OR seen_at IS NOT NULL OR passed_at IS NOT NULL OR "
            "dismissed_at IS NOT NULL",
            name="item_reads_act_check",
        ),
        sa.CheckConstraint("depth_bp = 0 OR read_at IS NOT NULL", name="item_reads_depth_open"),
        sa.PrimaryKeyConstraint("user_id", "edition_id", "item_id", name="item_reads_pkey"),
        sa.ForeignKeyConstraint(
            ["item_id", "user_id"],
            ["items.id", "items.user_id"],
            name="item_reads_item_id_user_fkey",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "read_clearings",
        sa.Column("user_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("scope_key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("generation", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "cleared_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id", "scope_key", name="read_clearings_pkey"),
        sa.CheckConstraint("generation >= 0", name="read_clearings_generation_nonnegative"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="read_clearings_user_id_fkey", ondelete="CASCADE"
        ),
    )

    op.create_table(
        "item_highlights",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("item_version_id", sa.Uuid(), nullable=False),
        sa.Column("block_index", sa.Integer(), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("colour", sa.Text(), server_default=sa.text("'amber'"), nullable=False),
        sa.Column("note", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("origin_edition_id", sa.Uuid()),
        sa.Column("origin_title", sa.Text()),
        sa.Column("origin_url", sa.Text()),
        sa.Column("origin_source_name", sa.Text()),
        sa.CheckConstraint("block_index >= 0", name="item_highlights_block_non_negative"),
        sa.ForeignKeyConstraint(
            ["origin_edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="item_highlights_origin_edition_id_user_fkey",
            ondelete="SET NULL (origin_edition_id)",
        ),
        sa.UniqueConstraint("id", "user_id", name="item_highlights_id_user_id_key"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="item_highlights_user_id_fkey", ondelete="CASCADE"
        ),
        sa.CheckConstraint(
            "colour IN ('amber', 'sky', 'rose', 'sage')", name="item_highlights_colour_known"
        ),
        sa.CheckConstraint("start_offset >= 0", name="item_highlights_start_non_negative"),
        sa.UniqueConstraint(
            "user_id",
            "item_version_id",
            "block_index",
            "start_offset",
            "end_offset",
            name="item_highlights_once_uq",
        ),
        sa.ForeignKeyConstraint(
            ["item_version_id", "user_id"],
            ["item_versions.id", "item_versions.user_id"],
            name="item_highlights_item_version_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="item_highlights_pkey"),
        sa.CheckConstraint("end_offset > start_offset", name="item_highlights_range_ordered"),
    )

    op.create_table(
        "notes",
        sa.Column(
            "id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
            primary_key=True,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column(
            "properties", pgsql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="notes_user_id_fkey", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("user_id", "title", name="notes_user_id_title_key"),
        sa.CheckConstraint("title <> ''", name="notes_title_present"),
        sa.CheckConstraint("jsonb_typeof(properties) = 'array'", name="notes_properties_array"),
        sa.UniqueConstraint("id", "user_id", name="notes_id_user_id_key"),
        sa.PrimaryKeyConstraint("id", name="notes_pkey"),
    )

    op.create_table(
        "note_marks",
        sa.Column("note_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("highlight_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("position", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("note_id", "highlight_id", name="note_marks_pkey"),
        sa.CheckConstraint("position >= 0", name="note_marks_position_non_negative"),
        sa.ForeignKeyConstraint(
            ["highlight_id", "user_id"],
            ["item_highlights.id", "item_highlights.user_id"],
            name="note_marks_highlight_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["note_id", "user_id"],
            ["notes.id", "notes.user_id"],
            name="note_marks_note_id_user_fkey",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "note_sources",
        sa.Column("note_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("item_version_id", sa.Uuid(), nullable=False),
        sa.Column("position", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("position >= 0", name="note_sources_position_non_negative"),
        sa.ForeignKeyConstraint(
            ["item_version_id", "user_id"],
            ["item_versions.id", "item_versions.user_id"],
            name="note_sources_item_version_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["note_id", "user_id"],
            ["notes.id", "notes.user_id"],
            name="note_sources_note_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("note_id", "item_id", name="note_sources_pkey"),
        sa.ForeignKeyConstraint(
            ["item_id", "user_id"],
            ["items.id", "items.user_id"],
            name="note_sources_item_id_user_fkey",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "note_aside_marks",
        sa.Column("note_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("highlight_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["note_id", "user_id"],
            ["notes.id", "notes.user_id"],
            name="note_aside_marks_note_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("note_id", "highlight_id", name="note_aside_marks_pkey"),
        sa.ForeignKeyConstraint(
            ["highlight_id", "user_id"],
            ["item_highlights.id", "item_highlights.user_id"],
            name="note_aside_marks_highlight_id_user_fkey",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "plugins",
        sa.Column("id", sa.Text(), nullable=False, primary_key=True),
        sa.Column("version", sa.Text(), nullable=False),
        sa.Column("manifest", pgsql.JSONB(), nullable=False),
        sa.Column("loaded", sa.Boolean(), nullable=False),
        sa.Column("error", sa.Text()),
        sa.Column(
            "scanned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("jsonb_typeof(manifest) = 'object'", name="plugins_manifest_check"),
    )

    op.create_table(
        "jobs",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False, primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("payload", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'pending'"), nullable=False),
        sa.Column(
            "run_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.Integer(), server_default=sa.text("5"), nullable=False),
        sa.Column("locked_by", sa.Text()),
        sa.Column("locked_at", sa.DateTime(timezone=True)),
        sa.Column("error", pgsql.JSONB()),
        sa.Column("dedupe_key", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid()),
        sa.Column("result", pgsql.JSONB()),
        sa.CheckConstraint("max_attempts >= 1", name="jobs_max_attempts_check"),
        sa.CheckConstraint("kind <> ''", name="jobs_kind_check"),
        sa.CheckConstraint(
            "state IN ('pending', 'running', 'succeeded', 'failed', 'dead', 'cancelled')",
            name="jobs_state_check",
        ),
        sa.PrimaryKeyConstraint("id", name="jobs_pkey"),
        sa.UniqueConstraint("id", "user_id", name="jobs_id_user_id_key"),
        sa.CheckConstraint("attempts >= 0", name="jobs_attempts_check"),
        sa.CheckConstraint("jsonb_typeof(payload) = 'object'", name="jobs_payload_check"),
        sa.CheckConstraint(_JOB_ERROR_CHECK, name="jobs_error_check"),
    )

    op.create_table(
        "job_requests",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("verb", sa.Text(), nullable=False),
        sa.Column("resource_id", sa.Text(), nullable=False),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("request_digest", sa.CHAR(64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response", pgsql.JSONB(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "expires_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now() + interval '24 hours'"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["job_id", "user_id"],
            ["jobs.id", "jobs.user_id"],
            name="job_requests_job_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "user_id", "verb", "resource_id", "idempotency_key", name="job_requests_pkey"
        ),
        sa.CheckConstraint("verb <> ''", name="job_requests_verb_check"),
        sa.CheckConstraint("resource_id <> ''", name="job_requests_resource_id_check"),
        sa.CheckConstraint("idempotency_key <> ''", name="job_requests_idempotency_key_check"),
        sa.CheckConstraint(
            "response_status >= 200 AND response_status <= 299",
            name="job_requests_response_status_check",
        ),
    )

    op.create_table(
        "worker_heartbeat",
        sa.Column("worker_id", sa.Text(), nullable=False, primary_key=True),
        sa.Column(
            "last_beat_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("info", pgsql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.CheckConstraint("jsonb_typeof(info) = 'object'", name="worker_heartbeat_info_check"),
    )

    op.create_table(
        "instance_settings",
        sa.Column("key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("value", pgsql.JSONB(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )

    op.create_table(
        "instance_secrets",
        sa.Column("name", sa.Text(), nullable=False, primary_key=True),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("updated_by", sa.Uuid()),
        sa.CheckConstraint("octet_length(payload) > 0", name="instance_secrets_payload_present"),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name="instance_secrets_updated_by_fkey",
            ondelete="SET NULL",
        ),
    )

    op.create_table(
        "paper_sources",
        sa.Column("paper_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("source_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("alias", sa.Text(), nullable=False),
        sa.Column("priority", sa.SmallInteger(), server_default=sa.text("3"), nullable=False),
        sa.Column("muted", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("section_key", sa.Text()),
        sa.Column("treatment", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.UniqueConstraint("paper_id", "alias", name="paper_sources_paper_id_alias_key"),
        sa.CheckConstraint(
            "alias ~ '^[a-z0-9][a-z0-9-]{0,31}$'", name="paper_sources_alias_format"
        ),
        sa.CheckConstraint("priority BETWEEN 1 AND 5", name="paper_sources_priority_check"),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="paper_sources_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("paper_id", "source_id", name="paper_sources_pkey"),
        sa.CheckConstraint(
            "treatment IS NULL OR treatment IN ('always_feature', 'list_only')",
            name="paper_sources_treatment_check",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="paper_sources_source_id_user_fkey",
            ondelete="RESTRICT",
        ),
    )

    op.create_table(
        "paper_sections",
        sa.Column("paper_id", sa.Uuid(), nullable=False, primary_key=True),
        sa.Column("section_key", sa.Text(), nullable=False, primary_key=True),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("room", sa.Text(), server_default=sa.text("'usual'"), nullable=False),
        sa.Column("hidden", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("position", sa.SmallInteger()),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("paper_id", "section_key", name="paper_sections_pkey"),
        sa.CheckConstraint("position IS NULL OR position >= 0", name="paper_sections_position_ok"),
        sa.CheckConstraint("room IN ('less', 'usual', 'more')", name="paper_sections_room_known"),
        sa.ForeignKeyConstraint(
            ["paper_id", "user_id"],
            ["papers.id", "papers.user_id"],
            name="paper_sections_paper_id_user_fkey",
            ondelete="CASCADE",
        ),
    )
