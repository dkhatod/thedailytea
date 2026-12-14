"""A source's channels: the reader-named words a section routes by.

A channel is not a taxonomy path and not a plugin concern: it is a tag on the
source that a section matches case-folded. This module owns the bounds, the
refusals and the one writer (`normalize_channels`) every channel path passes
through — adding, setting and bulk-assigning alike. `app.services.sources`
re-exports these names, so the routes keep one address for the source.
"""

from __future__ import annotations

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.repositories.errors import NotFoundError
from app.repositories.sources import SourceRepository

#: The tag the paper writes for the Substack preset (`services.sources`).
SUBSTACK_TAG = "substack"


# A channel is a reader-named word, not a taxonomy path. These bounds keep the
# list readable in the editor and refuse a paste that is really a document.
CHANNEL_MAX = 40
CHANNELS_MAX = 12

# Tags the paper writes itself (the source manager groups a Substack by
# `substack`). A reader never sees or edits them, so the channel API keeps them
# and refuses the name.
RESERVED_TAGS = frozenset({SUBSTACK_TAG})


class ChannelError(AppError):
    """A channel name the paper refuses, in the reader's terms.

    `code` is `invalid_channel` (blank or too long) or `too_many_channels`
    (more than `CHANNELS_MAX` on one source). The value is never echoed.
    """

    http_status = 422

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def normalize_channels(names: list[str]) -> list[str]:
    """Trim each name, drop blanks, and drop a repeat that differs in case.

    The first spelling wins, so the reader keeps what they typed: `Tech` and
    `tech` are one channel, shown as the first. Routing compares case-folded
    names (`services.compose`), so a section written `tech` still matches.
    """
    out: list[str] = []
    seen: set[str] = set()
    for name in names:
        clean = " ".join(name.split())
        if not clean:
            continue
        # Postgres text cannot contain NUL; it survives the squeeze above
        # (a NUL is not whitespace), so it must be refused here, at the one
        # door every channel write passes through, never echoed.
        if "\x00" in clean:
            raise ChannelError("invalid_channel", "a channel name cannot contain a NUL byte")
        if len(clean) > CHANNEL_MAX:
            raise ChannelError("invalid_channel", f"a channel name is at most {CHANNEL_MAX}")
        key = clean.casefold()
        if key in RESERVED_TAGS:
            raise ChannelError("reserved_channel", f"`{clean}` is set by the paper")
        if key in seen:
            continue
        seen.add(key)
        out.append(clean)
    if len(out) > CHANNELS_MAX:
        raise ChannelError("too_many_channels", f"a source has at most {CHANNELS_MAX} channels")
    return out


async def set_source_channels(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, tags: list[str]
) -> list[str]:
    """Replace one source's channels, keeping the paper's own tags. The caller commits."""
    repo = SourceRepository(session, user_id=user_id)
    channels = normalize_channels(tags)
    current = await repo.tags_of([source_id])
    kept = [tag for tag in current.get(source_id, []) if tag.casefold() in RESERVED_TAGS]
    await repo.set_tags(source_id, [*kept, *channels])
    return channels


async def assign_channels(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    source_ids: list[uuid.UUID],
    add: list[str],
    remove: list[str],
) -> int:
    """Add and remove channels on many sources; returns sources changed.

    One missing, archived or foreign source refuses the whole request with
    `NotFoundError`, so a bulk write is all-or-nothing. The caller commits.
    """
    repo = SourceRepository(session, user_id=user_id)
    wanted = list(dict.fromkeys(source_ids))
    current = await repo.tags_of(wanted)
    if len(current) != len(wanted):
        raise NotFoundError("source")
    adding = normalize_channels(add)
    dropping = {name.casefold() for name in normalize_channels(remove)}
    updates: dict[uuid.UUID, list[str]] = {}
    for source_id in wanted:
        reserved = [tag for tag in current[source_id] if tag.casefold() in RESERVED_TAGS]
        channels = [tag for tag in current[source_id] if tag.casefold() not in RESERVED_TAGS]
        kept = [tag for tag in channels if tag.casefold() not in dropping]
        merged = [*reserved, *normalize_channels([*kept, *adding])]
        if merged != current[source_id]:
            updates[source_id] = merged
    await repo.set_tags_many(updates)
    return len(updates)
