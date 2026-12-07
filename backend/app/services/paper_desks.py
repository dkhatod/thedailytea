"""A reader's section choices, checked against the style and handed to the editor (ADR-0138)."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.curated.contracts.style import Style
from app.curated.editor.ledger import ROOM_WEIGHTS
from app.curated.editor.topic_desks import style_for_followed_topics
from app.curated.facts.build import topic_word
from app.curated.styles import load_style
from app.repositories.profile_desks import DeskChoice, ProfileDeskRepository
from app.repositories.sources import SourceRepository

ROOMS = tuple(ROOM_WEIGHTS)


@dataclass(frozen=True)
class EditorChoices:
    """What the editor reads: opens, rooms, hides and positions, in the engine's own shapes."""

    rooms: dict[str, str] = field(default_factory=dict)
    hidden: frozenset[str] = frozenset()
    order: dict[str, int] = field(default_factory=dict)


def editor_choices(choices: Iterable[DeskChoice]) -> EditorChoices:
    """Rooms open desks (opt-in ones too), hides leave them out, positions order them."""
    rooms: dict[str, str] = {}
    hidden: set[str] = set()
    order: dict[str, int] = {}
    for choice in choices:
        if choice.hidden:
            hidden.add(choice.desk_id)
        else:
            rooms[choice.desk_id] = choice.room
        if choice.position is not None:
            order[choice.desk_id] = choice.position
    return EditorChoices(rooms, frozenset(hidden), order)


def validate(choices: Iterable[DeskChoice], style: Style) -> list[DeskChoice]:
    """Refuse a choice the style cannot honour, naming the fix; never repair it silently."""
    known = {row.id: row for row in style.desks}
    kept: list[DeskChoice] = []
    for choice in choices:
        row = known.get(choice.desk_id)
        if row is None:
            raise ValueError(f"unknown section {choice.desk_id!r}; Fix: name a style desk")
        if choice.room not in ROOMS:
            raise ValueError(f"room {choice.room!r} is not one of {', '.join(ROOMS)}")
        if row.fallback and choice.hidden:
            raise ValueError(f"{row.name} is where the rest of the paper goes and cannot be hidden")
        kept.append(choice)
    if len({choice.desk_id for choice in kept}) != len(kept):
        raise ValueError("a section is named twice")
    return kept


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
    absent = [choice for choice in await repository.list(profile_id) if choice.desk_id not in known]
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
