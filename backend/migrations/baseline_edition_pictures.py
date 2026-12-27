from __future__ import annotations

import sqlalchemy as sa
from alembic import op

_DIGEST_CHECK = "~ '^[0-9a-f]{64}$'"


def upgrade() -> None:
    op.create_table(
        "edition_pictures",
        sa.Column("edition_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("digest", sa.Text(), nullable=False),
        sa.Column("source_digest", sa.Text(), nullable=False),
        sa.Column("input_digest", sa.Text(), nullable=False),
        sa.Column("transform", sa.Text(), nullable=False),
        sa.Column("source_transform", sa.Text()),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("credit", sa.Text()),
        sa.Column("media_type", sa.Text(), nullable=False),
        sa.Column("width_px", sa.Integer(), nullable=False),
        sa.Column("height_px", sa.Integer(), nullable=False),
        sa.Column("bytes", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("edition_id", "digest", name="edition_pictures_pkey"),
        sa.ForeignKeyConstraint(
            ["edition_id", "user_id"],
            ["editions.id", "editions.user_id"],
            name="edition_pictures_edition_id_user_fkey",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(f"digest {_DIGEST_CHECK}", name="edition_pictures_digest_check"),
        sa.CheckConstraint(
            f"source_digest {_DIGEST_CHECK}", name="edition_pictures_source_digest_check"
        ),
        sa.CheckConstraint(
            f"input_digest {_DIGEST_CHECK}", name="edition_pictures_input_digest_check"
        ),
        sa.CheckConstraint("transform <> ''", name="edition_pictures_transform_check"),
        sa.CheckConstraint("media_type = 'image/webp'", name="edition_pictures_media_type_check"),
        sa.CheckConstraint("width_px > 0 AND height_px > 0", name="edition_pictures_size_check"),
        sa.CheckConstraint("octet_length(bytes) > 0", name="edition_pictures_bytes_check"),
        sa.CheckConstraint("source_url <> ''", name="edition_pictures_source_url_check"),
    )
