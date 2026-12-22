"""Search the sources and tags available to a paper settings draft."""

from __future__ import annotations

import base64
import binascii
import json
import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.paper_settings_search import PaperSettingsSearchRepository, SourceChoice
from app.repositories.profiles import ProfileRepository
from app.services.source_channels import RESERVED_TAGS


@dataclass(frozen=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None


@dataclass(frozen=True)
class DraftSection:
    key: str
    aliases: list[str]
    tags: list[str]


@dataclass(frozen=True)
class DraftCoverage:
    total: int
    routed: int
    sections: list[int]


async def lookup_sources(
    session: AsyncSession, *, user_id: uuid.UUID, profile_id: uuid.UUID, aliases: list[str]
) -> list[SourceChoice]:
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    return await PaperSettingsSearchRepository(session, user_id=user_id).lookup(
        profile_id=profile_id, aliases=aliases
    )


async def draft_coverage(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    sections: list[DraftSection],
) -> DraftCoverage:
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    # Use the composer's Unicode casefold semantics. PostgreSQL lower() does not
    # equate, for example, Straße and STRASSE. Stream rows to bound memory.
    rules = [
        (set(section.aliases), {tag.casefold() for tag in section.tags}) for section in sections
    ]
    counts = [0] * len(rules)
    total = routed = 0
    async for alias, tags in PaperSettingsSearchRepository(
        session, user_id=user_id
    ).coverage_sources(profile_id=profile_id):
        total += 1
        source_tags = {tag.casefold() for tag in tags}
        selected = False
        for index, (aliases, wanted_tags) in enumerate(rules):
            if (not aliases and not wanted_tags) or alias in aliases or wanted_tags & source_tags:
                counts[index] += 1
                selected = True
        routed += selected
    return DraftCoverage(total=total, routed=routed, sections=counts)


def _encode(
    kind: str, user_id: uuid.UUID, profile_id: uuid.UUID, query: str, key: list[str]
) -> str:
    data = [kind, str(user_id), str(profile_id), query, key]
    return base64.urlsafe_b64encode(json.dumps(data, separators=(",", ":")).encode()).decode()


def _decode(
    cursor: str | None, kind: str, user_id: uuid.UUID, profile_id: uuid.UUID, query: str
) -> list[str]:
    if not cursor:
        return []
    try:
        data = json.loads(base64.b64decode(cursor, altchars=b"-_", validate=True))
        if (
            not isinstance(data, list)
            or len(data) != 5
            or data[:4] != [kind, str(user_id), str(profile_id), query]
            or not isinstance(data[4], list)
            or len(data[4]) != (2 if kind == "sources" else 1)
            or not all(isinstance(item, str) for item in data[4])
        ):
            raise ValueError("invalid cursor")
        if kind == "sources":
            uuid.UUID(data[4][1])
        return data[4]
    except (ValueError, TypeError, binascii.Error, UnicodeError) as exc:
        raise ValueError("invalid cursor") from exc


async def search_sources(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    query: str,
    cursor: str | None,
    limit: int,
) -> Page[SourceChoice]:
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    key = _decode(cursor, "sources", user_id, profile_id, query)
    rows = await PaperSettingsSearchRepository(session, user_id=user_id).sources(
        profile_id=profile_id,
        query=query,
        after=key[0] if key else "",
        after_id=uuid.UUID(key[1]) if key else uuid.UUID(int=0),
        limit=limit + 1,
    )
    items = rows[:limit]
    next_cursor = (
        _encode("sources", user_id, profile_id, query, [items[-1].alias.lower(), str(items[-1].id)])
        if len(rows) > limit
        else None
    )
    return Page(items, next_cursor)


async def search_tags(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    profile_id: uuid.UUID,
    query: str,
    cursor: str | None,
    limit: int,
) -> Page[str]:
    await ProfileRepository(session, user_id=user_id).get(profile_id)
    key = _decode(cursor, "tags", user_id, profile_id, query)
    # Keep only the smallest page plus one continuation candidate. Streaming
    # avoids a library-sized allocation while preserving Python casefold rules.
    matches: dict[str, str] = {}
    after = key[0] if key else ""
    needle = query.casefold()
    async for spelling in PaperSettingsSearchRepository(session, user_id=user_id).tag_values(
        profile_id=profile_id
    ):
        folded = spelling.casefold()
        if folded in RESERVED_TAGS or folded <= after or needle not in folded:
            continue
        if folded in matches:
            matches[folded] = min(matches[folded], spelling)
        elif len(matches) < limit + 1:
            matches[folded] = spelling
        else:
            last = max(matches)
            if folded < last:
                del matches[last]
                matches[folded] = spelling
    ordered = sorted(matches)
    items = [matches[folded] for folded in ordered[:limit]]
    next_cursor = (
        _encode("tags", user_id, profile_id, query, [ordered[limit - 1]])
        if len(ordered) > limit
        else None
    )
    return Page(items, next_cursor)
