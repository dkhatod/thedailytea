"""Edition reads for the API (docs/auth-and-api.md §4; TASK-DK0003 review).

The API layer reaches persistence only through services (import-linter
contract: "Entry points do not touch repositories or models"). This module
is that hop for the editions list; the compose engine has its own service
(`app.services.compose`).
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Mapping
from datetime import datetime

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.edition_list import EditionListReadRepo

# What a quiet section says when its layout sets no `empty` copy.
DEFAULT_QUIET = "Nothing new today."


def quiet_sections(layout: Mapping[str, object], printed: Collection[str]) -> list[dict[str, str]]:
    """The sections that printed nothing, with the sentence that says so.

    A quiet section prints no band and no page: the renderer draws sections from
    placed items. That keeps paper and ink for news, but it also makes quiet
    look like broken. The edition page is the place to say which section was
    quiet and why, so the reader never has to guess (TASK-DK0102).
    """
    sections = layout.get("sections")
    if not isinstance(sections, list):
        return []
    quiet: list[dict[str, str]] = []
    for section in sections:
        if not isinstance(section, Mapping):
            continue
        key = section.get("key")
        if not isinstance(key, str) or key in printed:
            continue
        title = section.get("title")
        empty = section.get("empty")
        quiet.append(
            {
                "section_key": key,
                "title": title if isinstance(title, str) else key,
                "empty": empty if isinstance(empty, str) else DEFAULT_QUIET,
            }
        )
    return quiet


async def list_editions(
    session: AsyncSession,
    *,
    profile_id: uuid.UUID,
    user_id: uuid.UUID,
    limit: int,
    cursor: tuple[datetime, uuid.UUID] | None,
) -> list[RowMapping]:
    """One page of the caller's editions, newest first (keyset cursor)."""
    return await EditionListReadRepo(session).list_for_profile(
        profile_id=profile_id,
        user_id=user_id,
        limit=limit,
        cursor=cursor,
    )
