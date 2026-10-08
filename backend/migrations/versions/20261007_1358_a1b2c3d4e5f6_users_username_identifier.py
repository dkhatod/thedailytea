"""users: username primary identifier, email optional (ADR-0001).

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-10-07

Bootstrap note: this is the first migration, and some databases (the shared
cloud test box) were built by hand from docs/schema.md *before* ADR-0001.
The old databases have `email` (not null, unique, unique index `users_email_lower_key`)
and no `username`; the new ones have both. Every step is existence-guarded so
the same migration works against three shapes:

1. Brand-new databases (local dev container): no tables at all. Step 0
   creates `users` and `sessions` from §3.1 of docs/schema.md.
2. Hand-built databases from before ADR-0001: `users` with `email` as the
   identifier. Steps 1-3 convert them.
3. Hand-built databases after ADR-0001: already in the target shape; every
   step is a no-op.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "a1b2c3d4e5f6"
down_revision = None
branch_labels = None
depends_on = None


def _column_exists(conn: sa.Connection, column: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = 'users' AND column_name = :c"
        ),
        {"c": column},
    ).first()
    return row is not None


def _constraint_exists(conn: sa.Connection, name: str) -> bool:
    row = conn.execute(
        sa.text("SELECT 1 FROM pg_constraint WHERE conname = :n"),
        {"n": name},
    ).first()
    return row is not None


def _index_exists(conn: sa.Connection, name: str) -> bool:
    row = conn.execute(
        sa.text("SELECT 1 FROM pg_indexes WHERE schemaname = 'public' AND indexname = :n"),
        {"n": name},
    ).first()
    return row is not None


def _table_exists(conn: sa.Connection, table: str) -> bool:
    row = conn.execute(
        sa.text(
            "SELECT 1 FROM information_schema.tables"
            " WHERE table_schema = 'public' AND table_name = :t"
        ),
        {"t": table},
    ).first()
    return row is not None


def upgrade() -> None:
    conn = op.get_bind()

    # Step 0: brand-new databases have no tables at all. Create `users` and
    # `sessions` from §3.1 of docs/schema.md (username primary per ADR-0001).
    # Hand-built databases already have `users`, so they skip straight to the
    # conversion steps below.
    if not _table_exists(conn, "users"):
        op.create_table(
            "users",
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("username", sa.Text(), nullable=False),
            sa.Column("email", sa.Text(), nullable=True),
            sa.Column("password_hash", sa.Text(), nullable=False),
            sa.Column("timezone", sa.Text(), server_default=sa.text("'UTC'"), nullable=False),
            sa.Column(
                "interests", sa.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False
            ),
            sa.Column("role", sa.Text(), server_default=sa.text("'user'"), nullable=False),
            sa.Column("onboarded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("username", name="users_username_key"),
            sa.CheckConstraint(
                "username ~ '^[a-z0-9_]{3,24}$' AND username <> 'admin'",
                name="users_username_format",
            ),
            sa.CheckConstraint("role IN ('user', 'admin')", name="users_role_check"),
        )
        op.create_index(
            "users_email_key", "users", ["email"], unique=True, postgresql_where="email IS NOT NULL"
        )
    if not _table_exists(conn, "sessions"):
        op.create_table(
            "sessions",
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("user_id", sa.Uuid(), nullable=False),
            sa.Column("token_hash", sa.LargeBinary(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column(
                "last_seen_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.text("now()"),
                nullable=False,
            ),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("token_hash", name="sessions_token_hash_key"),
            sa.ForeignKeyConstraint(
                ["user_id"], ["users.id"], name="sessions_user_id_fkey", ondelete="CASCADE"
            ),
        )
        op.create_index("sessions_user_id_idx", "sessions", ["user_id"])
        op.create_index("sessions_expires_at_idx", "sessions", ["expires_at"])

    # Step 1: old databases have `email` as the identifier. Rename it to
    # `username`, drop whatever uniqueness it carried, and put a fresh
    # UNIQUE constraint on `username` (without it the rename would leave the
    # identifier non-unique).
    if _column_exists(conn, "email") and not _column_exists(conn, "username"):
        op.execute("ALTER TABLE users RENAME COLUMN email TO username")
        # A hand-built `UNIQUE email` creates a *constraint* index named
        # `users_email_key`, which `DROP INDEX` refuses. Drop the constraint
        # first, then any standalone index that may remain.
        if _constraint_exists(conn, "users_email_key"):
            op.drop_constraint("users_email_key", "users")
        for name in ("users_email_key", "users_email_lower_key"):
            if _index_exists(conn, name):
                op.execute(f"DROP INDEX {name}")
        if not _constraint_exists(conn, "users_username_key"):
            op.create_unique_constraint("users_username_key", "users", ["username"])

    # Step 2: username format, per ADR-0001.
    if not _constraint_exists(conn, "users_username_format"):
        op.execute(
            "ALTER TABLE users ADD CONSTRAINT users_username_format"
            " CHECK (username ~ '^[a-z0-9_]{3,24}$' AND username <> 'admin')"
        )

    # Step 3: optional email, unique when set (partial unique index).
    if not _column_exists(conn, "email"):
        op.add_column("users", sa.Column("email", sa.Text(), nullable=True))
    if not _index_exists(conn, "users_email_key"):
        op.create_index(
            "users_email_key", "users", ["email"], unique=True, postgresql_where="email IS NOT NULL"
        )


def downgrade() -> None:
    conn = op.get_bind()
    if _constraint_exists(conn, "users_username_format"):
        op.drop_constraint("users_username_format", "users")
    if _index_exists(conn, "users_email_key"):
        op.execute("DROP INDEX users_email_key")
    if _column_exists(conn, "email"):
        op.drop_column("users", "email")
    if _column_exists(conn, "username") and not _column_exists(conn, "email"):
        op.execute("ALTER TABLE users RENAME COLUMN username TO email")
        op.create_index("users_email_key", "users", ["email"], unique=True)
