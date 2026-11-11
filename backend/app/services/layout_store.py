"""Read and write a paper's layout: the store, not the rules (ADR-0038; TASK-DK0326).

`services/layouts` is the *validator* — the vocabulary the composer reads and the rules a save must
obey. This module is the **store**: two calls that read a row and write one, scoped to the user.

The split exists because the two jobs change for different reasons. A new setting (the owner's pin,
`TASK-DK0326`) is a rule, so it lands in the validator; a change in who may read or write a row, or
in what a surface gets back from a save, is the store's. Keeping them in one file made every new
key look like a persistence change, and `services/layouts` sat exactly at its line ceiling.

Nothing here decides whether a layout is valid: `set_layout` calls the validator, so the route
cannot save a layout the composer can only half-read.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.profiles import ProfileRepository
from app.services.layout_resolved import with_resolved
from app.services.layouts import validate_layout, without_legacy_feed_keys


async def get_layout(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> dict[str, Any]:
    """The paper's layout, with what each block prints at.

    Another user's paper is `NotFoundError`. The answer is added to a copy on the
    way out (`services.layout_resolved`), so the stored layout is what the caller
    holds and the next save writes it back unchanged.
    """
    stored = await ProfileRepository(session, user_id=user_id).get(profile_id)
    return with_resolved(stored.layout)


async def set_layout(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    layout: Mapping[str, Any],
) -> dict[str, Any]:
    """Store a validated layout, and answer with the paper just written.

    The 404 comes before validation: whether a paper exists is not a fact a
    validation message may leak. A layout saved before schema 3 is normalised
    first, so a paper the reader already owns can be saved again.

    The answer carries the same `resolved` a read does, so a surface that updates
    itself from a save stays truthful without reloading; the store holds only what
    the caller sent, because `validate_layout` refuses a block that carries it.
    """
    profiles = ProfileRepository(session, user_id=user_id)
    await profiles.get(profile_id)
    clean = without_legacy_feed_keys(layout)
    validate_layout(clean)
    stored = await profiles.update_layout(profile_id, layout=clean)
    return with_resolved(stored.layout)
