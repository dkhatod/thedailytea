"""Connected accounts: a per-user connection to an outside provider (ADR-0118).

Two tables, both owned by a user and removed with the account:

- `connections`: one row per (user, provider, provider account). It holds the
  provider's tokens **encrypted** (`SECRETS_KEY`, ADR-0014), never in the clear.
  Disconnecting clears the tokens and keeps the row, so a source that points at
  the connection comes back to life when the same account is connected again.
- `connection_states`: one row per sign-in that has been started. The `state`
  is stored only as a hash, is good for one use, and the row is tied to the user
  who began it, so a callback cannot be completed by someone else.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "000000000022"
down_revision = "000000000021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "connections",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("external_account_id", sa.Text(), nullable=False),
        sa.Column("display_name", sa.Text(), server_default=sa.text("''"), nullable=False),
        sa.Column(
            "scopes",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'::text[]"),
            nullable=False,
        ),
        sa.Column("refresh_token_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column("access_token_encrypted", sa.LargeBinary(), nullable=True),
        sa.Column("access_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Text(), server_default=sa.text("'connected'"), nullable=False),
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
        sa.PrimaryKeyConstraint("id", name="connections_pkey"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="connections_user_id_fkey", ondelete="CASCADE"
        ),
        # A later table that points at a connection can pin its owner with a
        # composite foreign key, as `profile_sources` does for `sources`.
        sa.UniqueConstraint("id", "user_id", name="connections_id_user_id_key"),
        sa.UniqueConstraint(
            "user_id", "provider", "external_account_id", name="connections_account_key"
        ),
        sa.CheckConstraint("provider IN ('spotify')", name="connections_provider_known"),
        sa.CheckConstraint(
            "status IN ('connected', 'needs_reconnect')", name="connections_status_known"
        ),
    )
    op.execute(
        "CREATE TRIGGER connections_updated_at BEFORE UPDATE ON connections"
        " FOR EACH ROW EXECUTE FUNCTION set_updated_at()"
    )

    op.create_table(
        "connection_states",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("provider", sa.Text(), nullable=False),
        sa.Column("state_hash", sa.Text(), nullable=False),
        sa.Column("code_verifier_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("return_to", sa.Text(), server_default=sa.text("'/sources'"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="connection_states_pkey"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="connection_states_user_id_fkey", ondelete="CASCADE"
        ),
        sa.UniqueConstraint("state_hash", name="connection_states_state_hash_key"),
        sa.CheckConstraint("provider IN ('spotify')", name="connection_states_provider_known"),
        sa.CheckConstraint("left(return_to, 1) = '/'", name="connection_states_return_to_local"),
    )
    op.create_index("connection_states_expires_at_idx", "connection_states", ["expires_at"])


def downgrade() -> None:
    op.drop_index("connection_states_expires_at_idx", table_name="connection_states")
    op.drop_table("connection_states")
    op.execute("DROP TRIGGER IF EXISTS connections_updated_at ON connections")
    op.drop_table("connections")
