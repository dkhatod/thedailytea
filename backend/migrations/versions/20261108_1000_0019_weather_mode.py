"""Persist the explicit source of an account weather location."""

import sqlalchemy as sa
from alembic import op

revision = "000000000019"
down_revision = "000000000018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "weather_prefs", sa.Column("mode", sa.Text(), nullable=False, server_default="manual")
    )
    op.create_check_constraint(
        "weather_prefs_mode_known", "weather_prefs", "mode IN ('manual', 'device')"
    )
    op.create_check_constraint(
        "weather_prefs_mode_location",
        "weather_prefs",
        "location_version IS NOT NULL OR mode = 'manual'",
    )


def downgrade() -> None:
    op.drop_constraint("weather_prefs_mode_location", "weather_prefs", type_="check")
    op.drop_constraint("weather_prefs_mode_known", "weather_prefs", type_="check")
    op.drop_column("weather_prefs", "mode")
