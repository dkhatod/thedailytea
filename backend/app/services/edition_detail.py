"""The reader's edition detail response, assembled from compact reads."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any, cast

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.edition_entries import item_entry
from app.repositories.edition_detail import EditionDetailReadRepo
from app.schemas.editions import EditionDetailResponse, EditionNote
from app.services.composer_record import CURRENT_VERSION
from app.services.editions import quiet_sections
from app.services.picture_page_need import owed_from_pictures, printed_pictures


async def read_edition_detail(
    session: AsyncSession, *, user_id: uuid.UUID, edition_id: uuid.UUID
) -> EditionDetailResponse | None:
    repo = EditionDetailReadRepo(session)
    edition = await repo.read_edition(
        user_id=user_id, edition_id=edition_id, version=CURRENT_VERSION
    )
    if edition is None:
        return None
    rows = await repo.read_items(user_id=user_id, edition_id=edition_id)
    entries = [
        item_entry(
            {
                **cast("Mapping[str, Any]", r),
                "payload": cast("Mapping[str, Any]", r).get("payload", {}),
                "display": cast("Mapping[str, Any]", r).get("display"),
                "frozen_sources": edition["frozen_sources"],
            }
        )
        for r in rows
    ]
    plan_pictures = await repo.read_printed_pictures(
        user_id=user_id, edition_id=edition_id, version=CURRENT_VERSION
    )
    entry_pictures = printed_pictures(
        *({"picture": entry.image} for entry in entries if entry.image)
    )
    return EditionDetailResponse(
        id=str(edition_id),
        profile_id=str(edition["profile_id"]),
        number=edition["number"],
        local_date=edition["local_date"],
        composed_at=edition["composed_at"],
        status=edition["status"],
        frozen_layout=edition["frozen_layout"],
        frozen_sources=edition["frozen_sources"],
        cut_window_count=edition["cut_window_count"],
        cut_seen_count=edition["cut_seen_count"],
        items=entries,
        page_count=edition["page_count"],
        geometry=edition["geometry"],
        type_spec=edition["type_spec"],
        composer_version=edition["composer_version"],
        plan_index_rows=edition["plan_index_rows"],
        quiet_sections=quiet_sections(
            edition["frozen_layout"], {entry.section_key for entry in entries}
        ),
        notes=cast("list[EditionNote]", edition["notes"] or []),
        owed_pictures=owed_from_pictures([*plan_pictures, *entry_pictures]),
        read_generation=edition["read_generation"],
        paper_generation=edition["paper_generation"],
    )
