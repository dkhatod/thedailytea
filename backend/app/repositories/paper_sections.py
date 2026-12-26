"""Paper sections, source routes and routing graph persistence (one scoped layer).

Everything filters by user_id; a foreign paper is a 404 (NotFoundError). `paper_sections`
owns a section's paper-stated fields for style desks and paper-owned custom sections.
`paper_source_routes` owns Also/Never relations; Home stays `paper_sources.section_key`.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.base import BaseRepository
from app.repositories.errors import NotFoundError


@dataclass(frozen=True)
class PaperSectionRow:
    key: str
    name: str | None
    parent: str | None
    custom: bool
    room: str
    hidden: bool
    position: int | None
    intent: dict[str, object] | None
    capabilities: tuple[str, ...] | None
    required_capabilities: tuple[str, ...]
    priority: int | None
    cap: int | None
    cloth: str | None = None


@dataclass(frozen=True)
class PaperSourceLink:
    source_id: uuid.UUID
    alias: str
    home: str | None
    priority: int
    muted: bool
    plugin_id: str
    name: str
    stated_name: str | None
    removed: bool


@dataclass(frozen=True)
class SourceRouteRow:
    source_id: uuid.UUID
    alias: str
    section: str
    relation: str


class PaperSectionRepository(BaseRepository):
    def __init__(self, session: AsyncSession, *, user_id: uuid.UUID) -> None:
        super().__init__(session, user_id=user_id)

    async def rows(self, paper_id: uuid.UUID) -> list[PaperSectionRow]:
        rows = await self._session.execute(
            text(
                "SELECT section_key, name, parent_section_key, custom, room, hidden,"
                " position, intent, capabilities, required_capabilities, priority, cap, cloth"
                " FROM paper_sections WHERE paper_id = :p AND user_id = :u"
                " ORDER BY position NULLS LAST, section_key"
            ),
            {"p": paper_id, "u": self.user_id},
        )
        return [
            PaperSectionRow(
                key=row["section_key"],
                name=row["name"],
                parent=row["parent_section_key"],
                custom=bool(row["custom"]),
                room=row["room"],
                hidden=bool(row["hidden"]),
                position=row["position"],
                intent=row["intent"] if isinstance(row["intent"], dict) else None,
                capabilities=(
                    tuple(str(one) for one in row["capabilities"])
                    if row["capabilities"] is not None
                    else None
                ),
                required_capabilities=tuple(
                    str(one) for one in (row["required_capabilities"] or [])
                ),
                priority=row["priority"],
                cap=row["cap"],
                cloth=row["cloth"],
            )
            for row in rows.mappings()
        ]

    async def replace(
        self,
        paper_id: uuid.UUID,
        rows: Sequence[PaperSectionRow],
        *,
        style_keys: set[str] | frozenset[str],
    ) -> None:
        await self._lock_paper(paper_id)
        desired = [row.key for row in rows]
        await self._session.execute(
            text(
                "DELETE FROM paper_sections WHERE paper_id = :p AND user_id = :u"
                " AND (custom = true OR section_key = ANY(CAST(:style AS text[])))"
                " AND NOT (section_key = ANY(CAST(:keep AS text[])))"
            ),
            {
                "p": paper_id,
                "u": self.user_id,
                "style": list(style_keys),
                "keep": desired,
            },
        )
        for row in rows:
            await self._session.execute(
                text(
                    "INSERT INTO paper_sections"
                    " (paper_id, user_id, section_key, room, hidden, position, name,"
                    " parent_section_key, cloth, custom, intent, capabilities,"
                    " required_capabilities, priority, cap)"
                    " VALUES (:p, :u, :k, :r, :h, :pos, :n, :par, :cloth, :c,"
                    " CAST(:i AS jsonb), CAST(:caps AS jsonb), CAST(:req AS jsonb),"
                    " :pri, :cap)"
                    " ON CONFLICT (paper_id, section_key) DO UPDATE SET"
                    " room = EXCLUDED.room, hidden = EXCLUDED.hidden,"
                    " position = EXCLUDED.position, name = EXCLUDED.name,"
                    " parent_section_key = EXCLUDED.parent_section_key,"
                    " custom = EXCLUDED.custom, intent = EXCLUDED.intent,"
                    " capabilities = EXCLUDED.capabilities,"
                    " required_capabilities = EXCLUDED.required_capabilities,"
                    " priority = EXCLUDED.priority, cap = EXCLUDED.cap,"
                    " updated_at = now()"
                ),
                {
                    "p": paper_id,
                    "u": self.user_id,
                    "k": row.key,
                    "r": row.room,
                    "h": row.hidden,
                    "pos": row.position,
                    "n": row.name,
                    "par": row.parent,
                    "cloth": row.cloth,
                    "c": row.custom,
                    "i": json.dumps(row.intent) if row.intent is not None else None,
                    "caps": (
                        json.dumps(list(row.capabilities)) if row.capabilities is not None else None
                    ),
                    "req": json.dumps(list(row.required_capabilities)),
                    "pri": row.priority,
                    "cap": row.cap,
                },
            )

    async def sources(self, paper_id: uuid.UUID) -> list[PaperSourceLink]:
        rows = await self._session.execute(
            text(
                "SELECT ps.source_id, ps.alias, ps.section_key, ps.priority, ps.muted,"
                " s.plugin_id, s.name, s.stated_name, s.removed_at"
                " FROM paper_sources ps JOIN sources s"
                " ON s.id = ps.source_id AND s.user_id = ps.user_id"
                " WHERE ps.paper_id = :p AND ps.user_id = :u ORDER BY ps.alias"
            ),
            {"p": paper_id, "u": self.user_id},
        )
        return [
            PaperSourceLink(
                source_id=row["source_id"],
                alias=row["alias"],
                home=row["section_key"],
                priority=int(row["priority"]),
                muted=bool(row["muted"]),
                plugin_id=row["plugin_id"],
                name=row["name"],
                stated_name=row["stated_name"],
                removed=row["removed_at"] is not None,
            )
            for row in rows.mappings()
        ]

    async def set_homes(self, paper_id: uuid.UUID, homes: Mapping[uuid.UUID, str | None]) -> None:
        await self._lock_paper(paper_id)
        for source_id, section in homes.items():
            await self._session.execute(
                text(
                    "UPDATE paper_sources SET section_key = :s"
                    " WHERE paper_id = :p AND user_id = :u AND source_id = :src"
                ),
                {"p": paper_id, "u": self.user_id, "src": source_id, "s": section},
            )

    async def list_routes(self, paper_id: uuid.UUID) -> list[SourceRouteRow]:
        rows = await self._session.execute(
            text(
                "SELECT r.source_id, ps.alias, r.section_key, r.relation"
                " FROM paper_source_routes r JOIN paper_sources ps"
                " ON ps.paper_id = r.paper_id AND ps.source_id = r.source_id"
                " AND ps.user_id = r.user_id"
                " WHERE r.paper_id = :p AND r.user_id = :u"
                " ORDER BY ps.alias, r.section_key"
            ),
            {"p": paper_id, "u": self.user_id},
        )
        return [
            SourceRouteRow(
                source_id=row["source_id"],
                alias=row["alias"],
                section=row["section_key"],
                relation=row["relation"],
            )
            for row in rows.mappings()
        ]

    async def replace_routes(
        self,
        paper_id: uuid.UUID,
        routes: Sequence[tuple[uuid.UUID, str, str]],
    ) -> None:
        await self._lock_paper(paper_id)
        await self._session.execute(
            text("DELETE FROM paper_source_routes WHERE paper_id = :p AND user_id = :u"),
            {"p": paper_id, "u": self.user_id},
        )
        for source_id, section, relation in routes:
            await self._session.execute(
                text(
                    "INSERT INTO paper_source_routes"
                    " (paper_id, user_id, source_id, section_key, relation)"
                    " VALUES (:p, :u, :src, :sec, :rel)"
                ),
                {
                    "p": paper_id,
                    "u": self.user_id,
                    "src": source_id,
                    "sec": section,
                    "rel": relation,
                },
            )

    async def graph(self, paper_id: uuid.UUID) -> dict[str, object] | None:
        value = await self._session.scalar(
            text("SELECT graph FROM paper_section_graphs WHERE paper_id = :p AND user_id = :u"),
            {"p": paper_id, "u": self.user_id},
        )
        return value if isinstance(value, dict) else None

    async def set_graph(self, paper_id: uuid.UUID, graph: dict[str, object] | None) -> None:
        await self._lock_paper(paper_id)
        if graph is None or graph == {"groups": [], "relations": []}:
            await self._session.execute(
                text("DELETE FROM paper_section_graphs WHERE paper_id = :p AND user_id = :u"),
                {"p": paper_id, "u": self.user_id},
            )
            return
        await self._session.execute(
            text(
                "INSERT INTO paper_section_graphs (paper_id, user_id, graph)"
                " VALUES (:p, :u, CAST(:g AS jsonb))"
                " ON CONFLICT (paper_id) DO UPDATE SET graph = EXCLUDED.graph"
            ),
            {"p": paper_id, "u": self.user_id, "g": json.dumps(graph)},
        )

    async def _lock_paper(self, paper_id: uuid.UUID) -> None:
        owned = await self._session.execute(
            text(
                "SELECT id FROM papers WHERE id = :p AND user_id = :u AND archived_at IS NULL"
                " FOR SHARE"
            ),
            {"p": paper_id, "u": self.user_id},
        )
        if owned.first() is None:
            raise NotFoundError("paper")
