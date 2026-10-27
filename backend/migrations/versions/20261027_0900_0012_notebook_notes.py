"""a notebook note keeps its own identity, and the material it keeps (ADR-0025).

A note is identified by its `id`, never its title: the title is a label a reader
may change, and a rename must not break the links that point at it. The vault
writer already carries that id in a file's frontmatter, so a note survives a
round trip through the filesystem.

`note_marks` and `note_sources` are the two relationships the notebook keeps. A
kept mark belongs to the note, not to the source it came from, so removing an
attached source hides only that source's unkept browsing material.

**Composite foreign keys, not single ones.** `(note_id, user_id)` points at
`notes(id, user_id)` and `(highlight_id, user_id)` at `item_highlights(id,
user_id)`, so a cross-tenant link is a foreign-key violation rather than a bug a
test has to catch (docs/data-model.md §8). `item_highlights` gains the unique
pair it needs for that; `id` is already its primary key, so the pair is unique by
construction.

`ON DELETE CASCADE` on `item_highlights` is the rule ADR-0025 states: a deleted
mark must not leave a dangling kept row in any note, and an undo that restores a
mark restores the same id, which is what the pins point at.

None of these tables references `item_versions`, so the retention registry
(`docs/extension-seams.md` §2 item 4) does not list them.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import constraint_exists, index_exists, table_exists

revision = "000000000012"
down_revision = "000000000011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    conn = op.get_bind()

    # The pair a composite foreign key needs on the mark side.
    if not constraint_exists(conn, "item_highlights_id_user_id_key"):
        op.create_unique_constraint(
            "item_highlights_id_user_id_key", "item_highlights", ["id", "user_id"]
        )

    if not table_exists(conn, "notes"):
        op.create_table(
            "notes",
            sa.Column(
                "id",
                postgresql.UUID(as_uuid=True),
                nullable=False,
                server_default=sa.text("gen_random_uuid()"),
            ),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("title", sa.Text(), nullable=False),
            sa.Column("body", sa.Text(), nullable=False, server_default=""),
            sa.Column(
                "properties",
                postgresql.JSONB(),
                nullable=False,
                server_default=sa.text("'[]'::jsonb"),
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                name="notes_user_id_fkey",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("id", name="notes_pkey"),
            sa.UniqueConstraint("id", "user_id", name="notes_id_user_id_key"),
            # Two notes may not want the same words: a duplicate title is
            # prevented here, so a link never has to guess (ADR-0025).
            sa.UniqueConstraint("user_id", "title", name="notes_user_id_title_key"),
            sa.CheckConstraint("title <> ''", name="notes_title_present"),
            sa.CheckConstraint(
                "jsonb_typeof(properties) = 'array'", name="notes_properties_array"
            ),
        )

    if not table_exists(conn, "note_marks"):
        op.create_table(
            "note_marks",
            sa.Column("note_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("highlight_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.ForeignKeyConstraint(
                ["note_id", "user_id"],
                ["notes.id", "notes.user_id"],
                name="note_marks_note_id_user_fkey",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["highlight_id", "user_id"],
                ["item_highlights.id", "item_highlights.user_id"],
                name="note_marks_highlight_id_user_fkey",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("note_id", "highlight_id", name="note_marks_pkey"),
            sa.CheckConstraint("position >= 0", name="note_marks_position_non_negative"),
        )

    if not index_exists(conn, "note_marks_highlight_idx"):
        op.create_index("note_marks_highlight_idx", "note_marks", ["highlight_id"])

    if not table_exists(conn, "note_sources"):
        op.create_table(
            "note_sources",
            sa.Column("note_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("item_id", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("now()"),
            ),
            sa.ForeignKeyConstraint(
                ["note_id", "user_id"],
                ["notes.id", "notes.user_id"],
                name="note_sources_note_id_user_fkey",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["item_id", "user_id"],
                ["items.id", "items.user_id"],
                name="note_sources_item_id_user_fkey",
                ondelete="CASCADE",
            ),
            sa.PrimaryKeyConstraint("note_id", "item_id", name="note_sources_pkey"),
            sa.CheckConstraint("position >= 0", name="note_sources_position_non_negative"),
        )

    if not index_exists(conn, "note_sources_item_idx"):
        op.create_index("note_sources_item_idx", "note_sources", ["item_id"])


def downgrade() -> None:
    op.drop_table("note_sources")
    op.drop_table("note_marks")
    op.drop_table("notes")
    op.drop_constraint("item_highlights_id_user_id_key", "item_highlights", type_="unique")
