"""A reader's section choices, checked against the style and handed to the editor (ADR-0138)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.style import Style
from app.curated.styles import load_style
from app.repositories.profile_desks import DeskChoice, ProfileDeskRepository
from app.repositories.sources import SourceRepository
from app.services.paper_reader_desks import READER_DESK_ID, ROOMS, editor_choices, validate
from app.services.source_sections import (
    style_for_followed_sources,
    topic_from_feed,
    words_for_desks,
)

__all__ = ["ROOMS", "DeskChoice", "editor_choices", "topic_from_feed", "validate"]


async def get_choices(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> list[DeskChoice]:
    return await ProfileDeskRepository(session, user_id=user_id).list(profile_id)


async def set_choices(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    choices: Iterable[DeskChoice],
    style: Style,
) -> list[DeskChoice]:
    kept = validate(choices, style)
    repository = ProfileDeskRepository(session, user_id=user_id)
    known = {row.id for row in style.desks}
    # A topic can disappear when its source is removed or muted. Keep its stated
    # choices so following it again does not silently reset the reader's paper.
    absent = [
        choice
        for choice in await repository.list(profile_id)
        if choice.desk_id not in known and not READER_DESK_ID.fullmatch(choice.desk_id)
    ]
    await repository.replace(profile_id, [*kept, *absent])
    return kept


async def followed_style(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID, style: Style | None = None
) -> Style:
    """The style a paper's followed sources ask for, before or after fetch."""
    linked = await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
    active = [one for one in linked if one.source.enabled and not one.muted]
    base = style or load_style("magazine")
    desks = [one.desk for one in active]
    words = [
        word
        for one in active
        if one.source.plugin_id == "google_news"
        for word in [topic_from_feed(one.source.config.get("feed"))]
        if word is not None
    ]
    words.extend(word for word in words_for_desks(base, desks) if word not in words)
    return style_for_followed_sources(base, tuple(dict.fromkeys(words)), desks)
