"""The paper settings surface's reads and writes, one scoped layer (ADR-0126).

The browser talks only to SvelteKit. SvelteKit calls these functions through the
internal API. Each one checks that the paper belongs to the caller before it
reads or writes, so another reader's paper is a 404, never a 403 or an empty
success. Routes commit; these functions never do.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.errors import NotFoundError
from app.repositories.library import (
    TREATMENTS,
    UNSET,
    LibraryFilters,
    LibraryPage,
    LibraryRepository,
    LibrarySummary,
    PaperSource,
)
from app.repositories.paper_memory import MemoryReport, PaperMemoryRepository
from app.repositories.profiles import ProfileRepository
from app.repositories.sources import ALIAS_MAX, SourceRepository

_ALIAS_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")


def _default_alias(name: str) -> str:
    alias = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")
    return alias[:ALIAS_MAX] or "source"


def _validate_source_choices(desk: object, treatment: object) -> None:
    if desk is not UNSET and desk is not None and (not str(desk).strip() or "\x00" in str(desk)):
        raise ValueError("desk")
    if treatment is not UNSET and treatment is not None and treatment not in TREATMENTS:
        raise ValueError("treatment")


@dataclass(frozen=True)
class LibraryResult:
    page: LibraryPage
    summary: LibrarySummary | None


async def _own_paper(session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> None:
    await ProfileRepository(session, user_id=user_id).get(profile_id)


async def list_library(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    q: str = "",
    desk: str | None = None,
    kind: str | None = None,
    bundle: str | None = None,
    changed: bool = False,
    failing: bool = False,
    quiet: bool = False,
    all_sources: bool = False,
    after_name: str = "",
    after_id: uuid.UUID | None = None,
    limit: int = 25,
) -> LibraryResult:
    """One page of sources and the counts that describe the scope."""
    filters = LibraryFilters(
        q=q,
        paper_id=profile_id,
        desk=desk,
        kind=kind,
        bundle=bundle,
        changed=changed,
        failing=failing,
        quiet=quiet,
    )
    repo = LibraryRepository(session, user_id=user_id)
    page = await repo.page(
        filters,
        after_name=after_name,
        after_id=after_id or uuid.UUID(int=0),
        limit=limit,
    )
    summary = None if after_name or after_id is not None else await repo.summary(filters)
    return LibraryResult(page=page, summary=summary)


async def change_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
    desk: object = UNSET,
    treatment: object = UNSET,
    muted: object = UNSET,
) -> PaperSource:
    """Change one source's desk, treatment or mute on one paper."""
    await _own_paper(session, user_id=user_id, profile_id=profile_id)
    # A blank desk and a desk carrying a NUL (which the text column cannot
    # store) are the same refusal, as an unknown treatment is below.
    _validate_source_choices(desk, treatment)
    repo = LibraryRepository(session, user_id=user_id)
    await repo.link(profile_id=profile_id, source_id=source_id)
    await repo.update_links(
        profile_id=profile_id,
        source_ids=[source_id],
        desk=desk,
        treatment=treatment,
        muted=muted,
    )
    return await repo.link(profile_id=profile_id, source_id=source_id)


async def follow_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
    alias: str | None = None,
    desk: object = UNSET,
    treatment: object = UNSET,
    muted: object = UNSET,
) -> PaperSource:
    """Link one live account source to one paper, optionally restoring its choices.

    The source must belong to the caller and not be archived. A stale link is
    read as not found by the change route; this follow route is the one that
    creates or restores the paper link and its saved desk, treatment and mute.
    """
    await _own_paper(session, user_id=user_id, profile_id=profile_id)
    _validate_source_choices(desk, treatment)
    if alias is not None and not _ALIAS_PATTERN.fullmatch(alias):
        raise ValueError("alias")
    sources = SourceRepository(session, user_id=user_id)
    source = await sources.get(source_id)
    if source.archived:
        raise NotFoundError("source")
    await sources.link(
        profile_id=profile_id,
        source_id=source_id,
        alias=alias or _default_alias(source.name),
    )
    repo = LibraryRepository(session, user_id=user_id)
    await repo.update_links(
        profile_id=profile_id,
        source_ids=[source_id],
        desk=desk,
        treatment=treatment,
        muted=muted,
    )
    return await repo.link(profile_id=profile_id, source_id=source_id)


async def remove_source(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    source_id: uuid.UUID,
) -> None:
    """Remove a source from one paper. The account keeps the source."""
    await _own_paper(session, user_id=user_id, profile_id=profile_id)
    repo = LibraryRepository(session, user_id=user_id)
    await repo.link(profile_id=profile_id, source_id=source_id)
    await repo.remove_links(profile_id=profile_id, source_ids=[source_id])


async def memory(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID
) -> MemoryReport:
    await _own_paper(session, user_id=user_id, profile_id=profile_id)
    return await PaperMemoryRepository(session, user_id=user_id).report(profile_id=profile_id)


async def forget(session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID) -> int:
    await _own_paper(session, user_id=user_id, profile_id=profile_id)
    return await PaperMemoryRepository(session, user_id=user_id).forget(profile_id=profile_id)
