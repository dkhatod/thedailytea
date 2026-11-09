"""Store account weather preferences, not weather observations."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "000000000018"
down_revision = "000000000017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weather_prefs",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_version", sa.Integer()),
        sa.Column("label", sa.Text()),
        sa.Column("latitude", sa.Numeric(5, 2)),
        sa.Column("longitude", sa.Numeric(5, 2)),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.CheckConstraint("unit IN ('F', 'C')", name="weather_prefs_unit_known"),
        sa.CheckConstraint(
            "(location_version IS NULL AND label IS NULL AND latitude IS NULL "
            "AND longitude IS NULL) "
            "OR (location_version IS NOT NULL AND location_version = 1 AND label IS NOT NULL "
            "AND length(label) BETWEEN 1 AND 200 AND latitude IS NOT NULL "
            "AND latitude BETWEEN -90 AND 90 AND longitude IS NOT NULL "
            "AND longitude BETWEEN -180 AND 180)",
            name="weather_prefs_location_valid",
        ),
    )


def downgrade() -> None:
    op.drop_table("weather_prefs")
