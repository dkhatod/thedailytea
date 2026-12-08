"""Instance secrets at rest: one encrypted row per named object (ADR-0128).

`instance_secrets` has no `user_id`, like `instance_settings`: the row belongs
to the instance. Nothing here decrypts; the caller holds `SECRETS_KEY` and the
named shape (`app.services.instance_secrets`).

Never log what passes through: `payload` is ciphertext, and the plaintext on
its way in is a credential.
"""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def get_secret(session: AsyncSession, name: str) -> bytes | None:
    """The stored ciphertext for `name`, or `None` when the instance has none."""
    row = await session.execute(
        text("SELECT payload FROM instance_secrets WHERE name = :n"), {"n": name}
    )
    value = row.scalar_one_or_none()
    return None if value is None else bytes(value)


async def put_secret(
    session: AsyncSession,
    *,
    name: str,
    payload: bytes,
    updated_by: uuid.UUID | None,
) -> None:
    """Store (or replace) `name`. The caller commits."""
    await session.execute(
        text(
            "INSERT INTO instance_secrets (name, payload, updated_at, updated_by)"
            " VALUES (:n, :p, now(), :by)"
            " ON CONFLICT (name) DO UPDATE"
            " SET payload = EXCLUDED.payload, updated_at = now(), updated_by = EXCLUDED.updated_by"
        ),
        {"n": name, "p": payload, "by": updated_by},
    )


async def delete_secret(session: AsyncSession, name: str) -> bool:
    """Remove `name`; True when a row was there. The caller commits."""
    row = await session.execute(
        text("DELETE FROM instance_secrets WHERE name = :n RETURNING name"), {"n": name}
    )
    return row.scalar_one_or_none() is not None


async def list_names(session: AsyncSession) -> list[str]:
    """Which secret objects this instance stores. Never the values."""
    rows = await session.execute(text("SELECT name FROM instance_secrets ORDER BY name"))
    return [str(one) for one in rows.scalars()]
