"""Reading one owned frozen edition's decision ledger without composing or writing."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_detail import EditionDetailReadRepo
from app.schemas.edition_why import EditionWhyResponse
from app.services.decision_ledger import build_edition_why, style_for_frozen


async def read_edition_why(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> EditionWhyResponse | None:
    """The ledger for one edition this reader owns, or None so the route answers 404."""
    repo = EditionDetailReadRepo(session)
    edition = await repo.read_edition(user_id=user_id, edition_id=edition_id)
    if edition is None:
        return None
    rows = await repo.read_items(user_id=user_id, edition_id=edition_id)
    style = style_for_frozen(edition["frozen_layout"])
    return build_edition_why(edition, cast("Sequence[Mapping[str, object]]", rows), style=style)
