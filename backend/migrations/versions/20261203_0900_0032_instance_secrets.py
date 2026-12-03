"""Instance app credentials live in the database, encrypted (ADR-0128).

The instance's outside-account app (ADR-0118: the Spotify client id and secret,
and the public address a provider returns the browser to) had one home: the
environment. That forces an operator to keep a password in a host file and to
rebuild a container to rotate it.

`instance_secrets` is one row per named secret object, encrypted with the same
`SECRETS_KEY` and the same Fernet helpers that protect a source's secrets
(`app.core.source_secrets`). It has no `user_id`: it belongs to the instance,
like `instance_settings`, and only the ops command writes it.

`updated_by` names the account that last wrote the row. It is `SET NULL` on
delete: losing the operator's account must not lose the instance's credentials.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations._guards import table_exists

revision = "000000000032"
down_revision = "000000000031"
branch_labels = None
depends_on = None

_TABLE = "instance_secrets"


def upgrade() -> None:
    conn = op.get_bind()
    if table_exists(conn, _TABLE):
        return
    op.create_table(
        _TABLE,
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("updated_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name="instance_secrets_updated_by_fkey",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("name", name="instance_secrets_pkey"),
        sa.CheckConstraint("length(payload) > 0", name="instance_secrets_payload_present"),
    )


def downgrade() -> None:
    op.drop_table(_TABLE)
