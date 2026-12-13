"""Qualification evidence at the decision boundary (slice B3, stage 1).

A `qualification` is one paper's evaluation of one exact version under one
fingerprint of its effective inputs (layout + per-source priority, hashed
at plan time as `evidence_key`): retrying the same evaluation inserts
nothing, changing only paper B's instructions mints B's new key while A's
row stands. `qualification_matches` are the structured reasons that
evaluation produced, one row per rule, both matches kept when rules
overlap (precedence between rules is an editorial decision this schema
deliberately does not settle).

Keys prove the pair, not just each id (postgres-architecture key proof):
a decision's `(item_version_id, item_id, user_id)` must name a real
version of that item, and `(item_id, source_id, user_id)` a real item of
that source — a perfectly valid rule from the wrong paper, or a version
from the wrong source, cannot be recorded. Matches hang off the decision
by composite FK, so a match cannot attach to another paper's decision.

Stage 1 scope, honestly: decisions are written at publication for the
versions the composer printed or cut, from the reasons those rows carry.
Pool items neither printed nor cut have no decision row yet.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "000000000038"
down_revision = "000000000037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "item_versions_id_item_user_uq",
        "item_versions",
        ["id", "item_id", "user_id"],
        unique=True,
    )
    op.create_index(
        "items_id_source_user_uq", "items", ["id", "source_id", "user_id"], unique=True
    )
    op.create_table(
        "qualifications",
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("profile_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("item_version_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_key", sa.Text(), nullable=False),
        sa.Column("edition_id", sa.Uuid(), nullable=True),
        sa.Column(
            "decided_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="qualifications_pkey"),
        sa.UniqueConstraint("id", "user_id", name="qualifications_id_user_uq"),
        sa.UniqueConstraint(
            "user_id",
            "profile_id",
            "item_version_id",
            "evidence_key",
            name="qualifications_evidence_uq",
        ),
        sa.ForeignKeyConstraint(
            ["profile_id", "user_id"],
            ["profiles.id", "profiles.user_id"],
            name="qualifications_profile_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["source_id", "user_id"],
            ["sources.id", "sources.user_id"],
            name="qualifications_source_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_version_id", "item_id", "user_id"],
            ["item_versions.id", "item_versions.item_id", "item_versions.user_id"],
            name="qualifications_item_version_id_item_id_user_fkey",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["item_id", "source_id", "user_id"],
            ["items.id", "items.source_id", "items.user_id"],
            name="qualifications_item_id_source_id_user_fkey",
            ondelete="RESTRICT",
        ),
        # CASCADE, not SET NULL: a composite SET NULL would also null the
        # NOT NULL user_id. A decision dying with its edition is coherent —
        # editions are append-only in the app, deleted only by user sweep.
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="qualifications_edition_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("evidence_key <> ''", name="qualifications_evidence_key_nonempty"),
    )
    op.create_table(
        "qualification_matches",
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("qualification_id", sa.Uuid(), nullable=False),
        sa.Column("rule_key", sa.Text(), nullable=False),
        sa.Column("reason", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="qualification_matches_pkey"),
        sa.UniqueConstraint(
            "qualification_id", "rule_key", name="qualification_matches_rule_uq"
        ),
        sa.ForeignKeyConstraint(
            ["qualification_id", "user_id"],
            ["qualifications.id", "qualifications.user_id"],
            name="qualification_matches_qualification_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "jsonb_typeof(reason) = 'object'", name="qualification_matches_reason_object"
        ),
    )


def downgrade() -> None:
    op.drop_table("qualification_matches")
    op.drop_table("qualifications")
    op.drop_index("items_id_source_user_uq", table_name="items")
    op.drop_index("item_versions_id_item_user_uq", table_name="item_versions")
