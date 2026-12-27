"""A reader's section choices, checked against the style and handed to the editor (ADR-0138)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.style import Style
from app.curated.editor.topic_desks import style_for_followed_topics
from app.curated.facts.build import topic_word
from app.curated.styles import load_style
from app.repositories.profile_desks import DeskChoice, ProfileDeskRepository
from app.repositories.sources import SourceRepository
from app.services.paper_reader_desks import READER_DESK_ID, ROOMS, editor_choices, validate

__all__ = ["ROOMS", "DeskChoice", "editor_choices", "validate"]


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


def topic_from_feed(feed: object) -> str | None:
    """A named topic or search says what its reader follows; opaque IDs say no name."""
    if not isinstance(feed, str):
        return None
    for prefix in ("topic:", "search:"):
        if feed.startswith(prefix):
            return topic_word(feed.removeprefix(prefix))
    return None


async def followed_style(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID, style: Style | None = None
) -> Style:
    """Give this paper only its followed Google News topics, before or after fetch."""
    linked = await SourceRepository(session, user_id=user_id).list_for_profile(profile_id)
    words = [
        word
        for one in linked
        if one.source.plugin_id == "google_news" and one.source.enabled and not one.muted
        for word in [topic_from_feed(one.source.config.get("feed"))]
        if word is not None
    ]
    return style_for_followed_topics(style or load_style("magazine"), words)
