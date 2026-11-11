"""Bounded, account-scoped selection queries for paper settings."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class SourceChoice:
    id: uuid.UUID
    alias: str
    name: str
    tags: list[str]


class PaperSettingsSearchRepository:
    # The lateral ID lookup prevents a stale estimate from scanning every source
    # of the user for every link. The join still checks the user on both rows.
    def __init__(self, session: AsyncSession, *, user_id: uuid.UUID) -> None:
        self._session = session
        self.user_id = user_id

    async def sources(
        self, *, profile_id: uuid.UUID, query: str, after: str, after_id: uuid.UUID, limit: int
    ) -> list[SourceChoice]:
        rows = await self._session.execute(
            text(
                "SELECT s.id, ps.alias, s.name, s.tags FROM profile_sources ps "
                "JOIN LATERAL (SELECT id, user_id, name, tags, archived_at FROM sources "
                "WHERE id = ps.source_id OFFSET 0) s ON s.user_id = ps.user_id "
                "WHERE ps.user_id = :user_id AND ps.profile_id = :profile_id "
                "AND s.archived_at IS NULL "
                "AND (strpos(lower(s.name), lower(:query)) > 0 "
                "OR strpos(lower(ps.alias), lower(:query)) > 0 "
                "OR EXISTS (SELECT 1 FROM unnest(s.tags) tag "
                "WHERE strpos(lower(tag), lower(:query)) > 0)) "
                "AND (lower(ps.alias), s.id) > (:after, :after_id) "
                "ORDER BY lower(ps.alias), s.id LIMIT :limit"
            ),
            {
                "user_id": self.user_id,
                "profile_id": profile_id,
                "query": query,
                "after": after,
                "after_id": after_id,
                "limit": limit,
            },
        )
        return [
            SourceChoice(id=r["id"], alias=r["alias"], name=r["name"], tags=r["tags"])
            for r in rows.mappings()
        ]

    async def lookup(self, *, profile_id: uuid.UUID, aliases: list[str]) -> list[SourceChoice]:
        rows = await self._session.execute(
            text(
                "SELECT s.id, ps.alias, s.name, s.tags FROM profile_sources ps "
                "JOIN LATERAL (SELECT id, user_id, name, tags, archived_at FROM sources "
                "WHERE id = ps.source_id OFFSET 0) s ON s.user_id = ps.user_id "
                "WHERE ps.user_id = :user_id AND ps.profile_id = :profile_id "
                "AND s.archived_at IS NULL AND ps.alias = ANY(CAST(:aliases AS text[])) "
                "ORDER BY lower(ps.alias), s.id"
            ),
            {"user_id": self.user_id, "profile_id": profile_id, "aliases": aliases},
        )
        return [
            SourceChoice(id=r["id"], alias=r["alias"], name=r["name"], tags=r["tags"])
            for r in rows.mappings()
        ]

    async def coverage_sources(
        self, *, profile_id: uuid.UUID
    ) -> AsyncIterator[tuple[str, list[str]]]:
        """Stream the whole scoped paper without building a full source list."""
        rows = await self._session.stream(
            text(
                "SELECT ps.alias, s.tags FROM profile_sources ps "
                "JOIN LATERAL (SELECT user_id, tags, archived_at FROM sources "
                "WHERE id = ps.source_id OFFSET 0) s ON s.user_id = ps.user_id "
                "WHERE ps.user_id = :user_id AND ps.profile_id = :profile_id "
                "AND s.archived_at IS NULL"
            ).execution_options(yield_per=500),
            {"user_id": self.user_id, "profile_id": profile_id},
        )
        async for row in rows.mappings():
            yield row["alias"], row["tags"]

    async def tag_values(self, *, profile_id: uuid.UUID) -> AsyncIterator[str]:
        """Stream tag spellings; the service applies Unicode casefold."""
        rows = await self._session.stream(
            text(
                "SELECT tag FROM profile_sources ps "
                "JOIN LATERAL (SELECT user_id, tags, archived_at FROM sources "
                "WHERE id = ps.source_id OFFSET 0) s ON s.user_id = ps.user_id "
                "CROSS JOIN LATERAL unnest(s.tags) tag "
                "WHERE ps.user_id = :user_id AND ps.profile_id = :profile_id "
                "AND s.archived_at IS NULL"
            ).execution_options(yield_per=500),
            {"user_id": self.user_id, "profile_id": profile_id},
        )
        async for row in rows.mappings():
            yield row["tag"]
