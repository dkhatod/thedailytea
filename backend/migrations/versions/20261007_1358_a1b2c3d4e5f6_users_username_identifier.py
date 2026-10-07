"""users: username primary identifier, email optional (ADR-0001).

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-10-07

Bootstrap note: this is the first migration, and some databases (the shared
cloud test box) were built by hand from docs/schema.md *before* ADR-0001.
The old databases have `email` (not null, unique, unique index `users_email_lower_key`)
and no `username`; the new ones have both. Every step is existence-guarded so
the same migration works against both shapes.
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


def upgrade() -> None:
    conn = op.get_bind()

    # Step 1: old databases have `email` as the identifier. Rename it to
    # `username`, drop whatever uniqueness it carried, and put a fresh
    # UNIQUE constraint on `username` (without it the rename would leave the
    # identifier non-unique).
    if _column_exists(conn, "email") and not _column_exists(conn, "username"):
        op.execute("ALTER TABLE users RENAME COLUMN email TO username")
        for name in ("users_email_key", "users_email_lower_key"):
            if _index_exists(conn, name):
                op.execute(f"DROP INDEX {name}")
        if _constraint_exists(conn, "users_email_key"):
            op.drop_constraint("users_email_key", "users")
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
