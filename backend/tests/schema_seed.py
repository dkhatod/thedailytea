"""Seed a profile on a database at any revision: before or after migration 0043.

The legacy columns (`layout`, `composer`) exist up to 0042 and are dropped by 0043; a migration
test that seeds at both revisions states only what its subject needs — the paper's name and
schedule — and this module writes whichever column set the database actually has.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text


def insert_profile(connection: object, *, user_id: uuid.UUID, name: str) -> uuid.UUID:
    """Insert one paper on the given connection, at any revision of the schema."""
    columns = connection.execute(  # type: ignore[attr-defined]
        text(
            "SELECT 1 FROM information_schema.columns"
            " WHERE table_schema = 'public' AND table_name = 'profiles'"
            " AND column_name = 'composer'"
        )
    ).scalar_one_or_none()
    statement = (
        "INSERT INTO profiles (user_id, name, schedule, layout, composer)"
        " VALUES (:u, :name, '{\"schema\": 1}'::jsonb, '{\"schema\": 1}'::jsonb, 'curated')"
        " RETURNING id"
        if columns
        else "INSERT INTO profiles (user_id, name, schedule)"
        " VALUES (:u, :name, '{\"schema\": 1}'::jsonb) RETURNING id"
    )
    return connection.execute(text(statement), {"u": user_id, "name": name}).scalar_one()  # type: ignore[attr-defined]
