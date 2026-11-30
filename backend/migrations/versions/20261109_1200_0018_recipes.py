"""A user's saved web recipes (ADR-0069).

A recipe is data, not code: a URL, an item selector and one selector per field.
The row is user-owned; another user's recipe is a 404, not a 403. The API
validates the document before it stores it, so a broken recipe never reaches
the source installer.

No foreign key to `item_versions`: a recipe is source configuration, not
content, so the retention registry does not list it.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import index_exists, table_exists

revision = "000000000018"
down_revision = "000000000017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if table_exists(op.get_bind(), "recipes"):
        return
    op.create_table(
        "recipes",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            nullable=False,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("recipe", postgresql.JSONB(), nullable=False),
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
            ["user_id"], ["users.id"], name="recipes_user_id_fkey", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="recipes_pkey"),
        sa.UniqueConstraint("user_id", "name", name="recipes_user_id_name_key"),
        sa.CheckConstraint("name <> ''", name="recipes_name_present"),
        sa.CheckConstraint("jsonb_typeof(recipe) = 'object'", name="recipes_recipe_object"),
    )
    if not index_exists(op.get_bind(), "recipes_user_id_created_idx"):
        op.create_index(
            "recipes_user_id_created_idx",
            "recipes",
            ["user_id", "created_at"],
        )


def downgrade() -> None:
    if table_exists(op.get_bind(), "recipes"):
        op.drop_table("recipes")
