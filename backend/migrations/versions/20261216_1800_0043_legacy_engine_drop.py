"""The legacy composer is deleted: its columns and every edition it wrote (ADR-0088 am.38).

Owner decision, 16 Dec 2026. The legacy composer engine and `app.rankers` are gone from the
code (S2/S3); this migration removes what the schema still carried for them:

1. **The paper's engine and layout columns.** `profiles.composer` (+ its CHECK
   `profiles_composer_known`), and `profiles.layout` with the generated `layout_schema`
   derived from it. Nothing reads or writes them after S3.
2. **The legacy-only edition columns.** `editions.composer_reasons` (no writer since the
   legacy fallback was deleted) and `editions.layout_schema` (the generated schema number of
   the legacy `frozen_layout`). `editions.frozen_layout`, `editions.composer_plan` and
   `editions.composer_version` stay: the curated composer owns all three (`curated_record.py`
   writes the frozen style and the editorial plan; `composer_record.py` binds the version).
3. **Every stored edition not produced by the current curated composer** — legacy rows and
   old curated rows alike — with their dependent `edition_page_plans`, `edition_items` and
   `edition_cuts`. `item_versions` are source content and are untouched.
   `profile_item_seen.first_edition_id`, `item_highlights.origin_edition_id` and
   `atlas_snapshots.edition_id` go NULL by their own `ON DELETE SET NULL`; `item_reads`,
   `publication_requests` and `qualifications` cascade with the edition.

The predicate names the current curated version the engine composes today,
`curated/<SCHEMA_VERSION>` (`services/composer_record.CURRENT_VERSION`); the test
`tests/test_migration_legacy_engine_drop.py` pins this module's constant to that one.

**Destructive and irreversible.** The rows deleted here are not recoverable: the downgrade
restores the dropped columns (empty — `profiles.layout` has no safe value to invent and the
old rows are gone) and never resurrects an edition, its plan or its rows.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import column_exists, constraint_exists

revision = "000000000043"
down_revision = "000000000042"
branch_labels = None
depends_on = None

#: The version the curated composer writes at this revision (`composer/<sub>`: see
#: `services/composer_record.py`). Frozen here on purpose: importing the living constant
#: would let a future schema bump change what this historical migration deletes.
CURRENT_CURATED_VERSION = "curated/13"


def upgrade() -> None:
    conn = op.get_bind()
    # RESTRICT children first; the CASCADE dependents follow their edition.
    for statement in (
        "DELETE FROM edition_items WHERE edition_id IN"
        " (SELECT id FROM editions WHERE composer_version IS DISTINCT FROM :current)",
        "DELETE FROM edition_cuts WHERE edition_id IN"
        " (SELECT id FROM editions WHERE composer_version IS DISTINCT FROM :current)",
        "DELETE FROM editions WHERE composer_version IS DISTINCT FROM :current",
    ):
        op.execute(sa.text(statement).bindparams(current=CURRENT_CURATED_VERSION))

    if constraint_exists(conn, "profiles_composer_known"):
        op.drop_constraint("profiles_composer_known", "profiles", type_="check")
    for table, column in (
        ("profiles", "composer"),
        ("profiles", "layout_schema"),
        ("profiles", "layout"),
        ("editions", "composer_reasons"),
        ("editions", "layout_schema"),
    ):
        if column_exists(conn, table, column):
            op.drop_column(table, column)


def downgrade() -> None:
    # Lossy by design: the deleted editions and their payloads are not restorable. The
    # columns come back in the shape the schema had before 0043, empty.
    op.add_column(
        "editions",
        sa.Column(
            "layout_schema",
            sa.Integer(),
            sa.Computed("((frozen_layout ->> 'schema'::text))::integer", persisted=True),
            nullable=True,
        ),
    )
    op.add_column(
        "editions",
        sa.Column("composer_reasons", postgresql.JSONB(), nullable=True),
    )
    # The default is a schema-carrying object only because the generated NOT NULL
    # `layout_schema` must compute for rows that exist; it is dropped right after.
    op.add_column(
        "profiles",
        sa.Column(
            "layout",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("""'{"schema": 1}'::jsonb"""),
        ),
    )
    op.create_check_constraint(
        "profiles_layout_check", "profiles", "jsonb_typeof(layout) = 'object'"
    )
    op.add_column(
        "profiles",
        sa.Column(
            "layout_schema",
            sa.Integer(),
            sa.Computed("((layout ->> 'schema')::integer)", persisted=True),
            nullable=False,
        ),
    )
    op.alter_column("profiles", "layout", server_default=None)
    op.add_column(
        "profiles",
        sa.Column("composer", sa.Text(), nullable=False, server_default="curated"),
    )
    op.create_check_constraint(
        "profiles_composer_known",
        "profiles",
        "composer IN ('legacy', 'intent', 'curated')",
    )
