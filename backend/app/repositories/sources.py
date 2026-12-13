"""User-scoped source queries (docs/schema.md §3.3, docs/data-model.md §4).

`sources` is user configuration; `source_state` is the worker's bookkeeping
and carries no `user_id`, so every statement on it is scoped through a join or
sub-select on `sources.user_id`.
"""

from __future__ import annotations

import datetime as dt
import json
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import RowMapping

from app.repositories.base import BaseRepository, rowcount
from app.repositories.errors import NotFoundError

ALIAS_MAX = 32
SOURCE_FAILURE_THRESHOLD = 3


@dataclass(frozen=True)
class Source:
    id: uuid.UUID
    plugin_id: str
    name: str
    config: dict[str, Any]
    tags: list[str]
    enabled: bool
    archived: bool
    health: str
    consecutive_failures: int


@dataclass(frozen=True)
class LinkedSource:
    """A source as one paper sees it: with its alias, priority and mute flag."""

    source: Source
    alias: str
    priority: int
    muted: bool
    last_run_status: str | None
    last_run_error: str | None
    last_run_at: dt.datetime | None
    last_success_at: dt.datetime | None
    # Entries the latest run produced. 0 on an OK run: the feed read fine but held
    # nothing the paper can print (no full article text).
    last_run_items: int | None = None
    # The short technical note the run recorded (e.g. "http 400"), so the card
    # can name the evidence instead of only the kind (docs/adr/0061).
    last_run_error_detail: str | None = None


@dataclass(frozen=True)
class SourceSettingsBundle:
    """Everything the settings card needs, from one round-trip.

    `sources` row, its fetch health, its encrypted secrets and the loaded
    plugin's config schema, in a single query (sources ⋈ source_state ⋈
    plugins). `plugins` is instance-scoped — it carries no `user_id` — so the
    join adds no cross-user surface. The ciphertext rides this bundle, not
    `Source`, so an ordinary read still cannot leak it into a response by
    accident.
    """

    source: Source
    secrets_encrypted: bytes | None
    config_schema: dict[str, Any] | None


class SourceRepository(BaseRepository):
    async def create_or_unarchive(
        self,
        *,
        plugin_id: str,
        name: str,
        config: dict[str, Any],
        config_hash: str,
        tags: list[str],
    ) -> tuple[uuid.UUID, bool, bool, dt.datetime]:
        """Insert a source, or revive the one with the same config.

        The unique index on `(user_id, plugin_id, config_hash)` is total, so a
        refollow un-archives the existing row instead of adding a duplicate
        (docs/data-model.md §4). Returns `(id, created)`.

        Only a genuine restoration (the row was archived) resets shared fetch
        health. Reusing an *active* source — following it in a second paper —
        leaves `source_state` untouched: that health belongs to every paper
        already following it (ADR-0150, brief A).

        Returns `(id, created, restored, updated_at)`: lifecycle comes from
        the row locked below in this transaction (the winning write), never
        from a preflight read in the caller, and `updated_at` — bumped on
        every upsert — is the token a later first-fetch check must match
        before it may archive this source (see `archive_if_unchanged`).
        """
        prior = await self._session.execute(
            text(
                "SELECT archived_at IS NOT NULL AS archived FROM sources"
                " WHERE user_id = :user_id AND plugin_id = :plugin_id"
                " AND config_hash = :hash FOR UPDATE"
            ),
            {"user_id": self.user_id, "plugin_id": plugin_id, "hash": config_hash},
        )
        prior_row = prior.mappings().first()
        was_archived = bool(prior_row["archived"]) if prior_row is not None else False
        row = await self._session.execute(
            text(
                "INSERT INTO sources (user_id, plugin_id, name, config, config_hash, tags)"
                " VALUES (:user_id, :plugin_id, :name, CAST(:config AS jsonb), :hash, :tags)"
                " ON CONFLICT (user_id, plugin_id, config_hash) DO UPDATE"
                " SET archived_at = NULL, enabled = true, updated_at = now()"
                " RETURNING id, (xmax = 0) AS created, updated_at"
            ),
            {
                "user_id": self.user_id,
                "plugin_id": plugin_id,
                "name": name,
                "config": json.dumps(config),
                "hash": config_hash,
                "tags": tags,
            },
        )
        record = row.mappings().one()
        created = bool(record["created"])
        await self._session.execute(
            text("INSERT INTO source_state (source_id) VALUES (:id) ON CONFLICT DO NOTHING"),
            {"id": record["id"]},
        )
        if was_archived:
            # A restoration starts fresh: the archived source's old failure
            # count and health are stale. An active reuse reaches here with
            # was_archived=False and keeps its shared health.
            await self._session.execute(
                text(
                    "UPDATE source_state SET consecutive_failures = 0, health = 'unknown'"
                    " WHERE source_id = ("
                    "   SELECT id FROM sources WHERE id = :id AND user_id = :user_id"
                    " )"
                ),
                {"id": record["id"], "user_id": self.user_id},
            )
        return record["id"], created, was_archived, record["updated_at"]

    async def get(self, source_id: uuid.UUID) -> Source:
        row = await self._session.execute(
            text(
                "SELECT s.id, s.plugin_id, s.name, s.config, s.tags, s.enabled,"
                " s.archived_at IS NOT NULL AS archived,"
                " coalesce(st.health, 'unknown') AS health,"
                " coalesce(st.consecutive_failures, 0) AS consecutive_failures"
                " FROM sources s LEFT JOIN source_state st ON st.source_id = s.id"
                " WHERE s.id = :id AND s.user_id = :user_id"
            ),
            {"id": source_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("source")
        return _source(record)

    async def get_settings_bundle(self, source_id: uuid.UUID) -> SourceSettingsBundle:
        """One round-trip for the settings card: row + health + secrets + schema.

        The settings read used to be three serial queries — `get`, `get_secrets`
        (the same row again) and a plugins lookup — each a full round-trip to
        the database. On a cloud connection that is the whole perceived cost
        of opening the card. `plugin_id` comes from the source row, so the
        three reads were dependent and could not simply run in parallel; one
        joined query is the fix. Another user's source is `NotFoundError`, as
        before.
        """
        row = await self._session.execute(
            text(
                "SELECT s.id, s.plugin_id, s.name, s.config, s.tags, s.enabled,"
                " s.archived_at IS NOT NULL AS archived,"
                " coalesce(st.health, 'unknown') AS health,"
                " coalesce(st.consecutive_failures, 0) AS consecutive_failures,"
                " s.secrets_encrypted,"
                " p.manifest -> 'config_schema' AS config_schema"
                " FROM sources s"
                " LEFT JOIN source_state st ON st.source_id = s.id"
                " LEFT JOIN plugins p ON p.id = s.plugin_id AND p.loaded"
                " WHERE s.id = :id AND s.user_id = :user_id"
            ),
            {"id": source_id, "user_id": self.user_id},
        )
        record = row.mappings().first()
        if record is None:
            raise NotFoundError("source")
        schema = record["config_schema"]
        return SourceSettingsBundle(
            _source(record),
            record["secrets_encrypted"],
            schema if isinstance(schema, dict) else None,
        )

    async def link(
        self, *, profile_id: uuid.UUID, source_id: uuid.UUID, alias: str
    ) -> tuple[str, bool]:
        """Return the alias and whether this call added the paper link.

        Already linked: the existing alias is kept. A taken alias gets a
        numeric suffix (`name-2`, `name-3`, ...). The composite foreign keys
        reject a paper or source that belongs to another user.

        A real insertion opens a follow episode in the same transaction
        (slice B2); the already-linked and race-loser paths open none.
        """
        await self.lock_profile(profile_id)
        existing = await self._session.execute(
            text(
                "SELECT source_id, alias FROM profile_sources"
                " WHERE profile_id = :profile_id AND user_id = :user_id"
            ),
            {"profile_id": profile_id, "user_id": self.user_id},
        )
        taken: set[str] = set()
        for record in existing.mappings():
            if record["source_id"] == source_id:
                return record["alias"], False
            taken.add(record["alias"])

        chosen = alias
        n = 2
        while chosen in taken:
            suffix = f"-{n}"
            chosen = f"{alias[: ALIAS_MAX - len(suffix)]}{suffix}"
            n += 1

        # ON CONFLICT on the link PK: two identical adds racing in separate
        # sessions both reach here; the loser waits, inserts nothing, and
        # re-reads the winner's alias below instead of unique-violating.
        inserted = await self._session.execute(
            text(
                "INSERT INTO profile_sources (profile_id, source_id, alias, user_id)"
                " VALUES (:profile_id, :source_id, :alias, :user_id)"
                " ON CONFLICT (profile_id, source_id) DO NOTHING RETURNING alias"
            ),
            {
                "profile_id": profile_id,
                "source_id": source_id,
                "alias": chosen,
                "user_id": self.user_id,
            },
        )
        row = inserted.mappings().first()
        if row is not None:
            await self._session.execute(
                text(
                    "INSERT INTO follow_episodes (user_id, profile_id, source_id)"
                    " VALUES (:user_id, :profile_id, :source_id)"
                ),
                {
                    "user_id": self.user_id,
                    "profile_id": profile_id,
                    "source_id": source_id,
                },
            )
            return str(row["alias"]), True
        winner = await self._session.execute(
            text(
                "SELECT alias FROM profile_sources"
                " WHERE profile_id = :profile_id AND source_id = :source_id"
                " AND user_id = :user_id"
            ),
            {"profile_id": profile_id, "source_id": source_id, "user_id": self.user_id},
        )
        existing_row = winner.mappings().first()
        if existing_row is None:  # deleted between the conflict and the re-read
            raise NotFoundError("source")
        return str(existing_row["alias"]), False

    async def tag_context(self) -> list[dict[str, object]]:
        """Every live link of this user, with the source's tags and plugin.

        One row per (paper, source). The tag dry run needs the source's own
        tags and the plugin that decides which kinds it may emit; it must never
        read another user's rows.
        """
        rows = await self._session.execute(
            text(
                "SELECT ps.profile_id, ps.alias, s.id AS source_id, s.plugin_id, s.tags"
                " FROM profile_sources ps"
                " JOIN sources s ON s.id = ps.source_id AND s.user_id = ps.user_id"
                " WHERE ps.user_id = :user_id AND s.enabled AND s.archived_at IS NULL"
                "   AND NOT ps.muted"
                " ORDER BY ps.profile_id, ps.alias"
            ),
            {"user_id": self.user_id},
        )
        return [dict(record) for record in rows.mappings()]

    async def list_for_profile(self, profile_id: uuid.UUID) -> list[LinkedSource]:
        """The paper's live sources with their latest run, in alias order."""
        rows = await self._session.execute(
            text(
                "SELECT s.id, s.plugin_id, s.name, s.config, s.tags, s.enabled,"
                " s.archived_at IS NOT NULL AS archived,"
                " coalesce(st.health, 'unknown') AS health,"
                " coalesce(st.consecutive_failures, 0) AS consecutive_failures,"
                " ps.alias, ps.priority, ps.muted,"
                " r.status AS run_status, r.error_code AS run_error,"
                " r.error_detail AS run_error_detail, r.started_at AS run_at,"
                " r.items_seen AS run_items,"
                " (SELECT max(started_at) FROM source_runs"
                "   WHERE source_id = s.id AND user_id = :user_id"
                "   AND status IN ('ok', 'partial')) AS success_at"
                " FROM profile_sources ps"
                " JOIN sources s ON s.id = ps.source_id AND s.user_id = ps.user_id"
                " LEFT JOIN source_state st ON st.source_id = s.id"
                " LEFT JOIN LATERAL ("
                "   SELECT status, error_code, error_detail, started_at, items_seen"
                "   FROM source_runs"
                "   WHERE source_id = s.id AND user_id = :user_id"
                "   ORDER BY started_at DESC LIMIT 1"
                " ) r ON true"
                " WHERE ps.profile_id = :profile_id AND ps.user_id = :user_id"
                " AND s.archived_at IS NULL"
                " ORDER BY ps.alias"
            ),
            {"profile_id": profile_id, "user_id": self.user_id},
        )
        return [
            LinkedSource(
                source=_source(record),
                alias=record["alias"],
                priority=record["priority"],
                muted=record["muted"],
                last_run_status=record["run_status"],
                last_run_error=record["run_error"],
                last_run_error_detail=record["run_error_detail"],
                last_run_at=record["run_at"],
                last_success_at=record["success_at"],
                last_run_items=record["run_items"],
            )
            for record in rows.mappings()
        ]

    async def archive(self, source_id: uuid.UUID) -> None:
        """Soft-delete a source (docs/data-model.md §4). Another user's is `NotFoundError`.

        Items already fetched and editions already made keep their rows; the
        composer, ingest and the paper's source list skip archived sources.
        Following the same feed again un-archives it (`create_or_unarchive`).
        """
        result = await self._session.execute(
            text(
                "UPDATE sources SET archived_at = now(), updated_at = now()"
                " WHERE id = :id AND user_id = :user_id AND archived_at IS NULL"
            ),
            {"id": source_id, "user_id": self.user_id},
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")

    async def archive_if_unchanged(
        self, source_id: uuid.UUID, *, expected_updated_at: dt.datetime
    ) -> bool:
        """Archive only if the source is unchanged since `expected_updated_at`.

        The stale-verification guard (brief A): a first-fetch check that
        started before the reader removed and re-followed this source must
        not archive the restored row. Every follow bumps `updated_at`, so a
        mismatch means a later act superseded the check. Returns whether
        the archive happened; a mismatch is not an error.
        """
        result = await self._session.execute(
            text(
                "UPDATE sources SET archived_at = now(), updated_at = now()"
                " WHERE id = :id AND user_id = :user_id AND archived_at IS NULL"
                " AND updated_at = :expected"
            ),
            {
                "id": source_id,
                "user_id": self.user_id,
                "expected": expected_updated_at,
            },
        )
        return rowcount(result) == 1

    async def ever_linked(self, profile_id: uuid.UUID) -> bool:
        """Whether the paper has ever had a source, a removed one included."""
        row = await self._session.execute(
            text(
                "SELECT EXISTS (SELECT 1 FROM profile_sources"
                " WHERE profile_id = :profile_id AND user_id = :user_id)"
            ),
            {"profile_id": profile_id, "user_id": self.user_id},
        )
        return bool(row.scalar_one())

    async def paper_of(self, source_id: uuid.UUID) -> uuid.UUID:
        """A paper this live source is linked to (the one an on-demand fetch is queued for)."""
        row = await self._session.execute(
            text(
                "SELECT ps.profile_id FROM profile_sources ps"
                " JOIN sources s ON s.id = ps.source_id AND s.user_id = ps.user_id"
                " WHERE ps.source_id = :id AND ps.user_id = :user_id"
                " AND s.archived_at IS NULL ORDER BY ps.created_at LIMIT 1"
            ),
            {"id": source_id, "user_id": self.user_id},
        )
        profile_id = row.scalar_one_or_none()
        if profile_id is None:
            raise NotFoundError("source")
        return profile_id

    async def get_secrets(self, source_id: uuid.UUID) -> bytes | None:
        """The source's encrypted secrets (docs/adr/0014); `None` when it has none.

        Kept out of `Source` on purpose: secrets never ride along with an
        ordinary read, so they cannot reach a response by accident.
        """
        row = await self._session.execute(
            text("SELECT secrets_encrypted FROM sources WHERE id = :id AND user_id = :user_id"),
            {"id": source_id, "user_id": self.user_id},
        )
        record = row.first()
        if record is None:
            raise NotFoundError("source")
        return record[0]

    async def get_plugin_state(self, source_id: uuid.UUID) -> dict[str, Any]:
        """The plugin's small per-source state (ETag, cursor), scoped by the join.

        A source that exists but has no state row reads as `{}`. Another user's
        source is `NotFoundError`, as everywhere else in this repository.
        """
        row = await self._session.execute(
            text(
                "SELECT st.state FROM sources s"
                " LEFT JOIN source_state st ON st.source_id = s.id"
                " WHERE s.id = :id AND s.user_id = :user_id"
            ),
            {"id": source_id, "user_id": self.user_id},
        )
        record = row.first()
        if record is None:
            raise NotFoundError("source")
        value = record[0]
        return dict(value) if isinstance(value, dict) else {}

    async def set_plugin_state(self, source_id: uuid.UUID, state: dict[str, Any]) -> None:
        """Write the plugin's state back through the source's scope."""
        result = await self._session.execute(
            text(
                "INSERT INTO source_state (source_id, state)"
                " SELECT s.id, CAST(:state AS jsonb) FROM sources s"
                " WHERE s.id = :id AND s.user_id = :user_id"
                " ON CONFLICT (source_id) DO UPDATE SET state = EXCLUDED.state"
            ),
            {"id": source_id, "user_id": self.user_id, "state": json.dumps(state)},
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")

    async def update_settings(
        self, source_id: uuid.UUID, *, config: dict[str, Any], secrets_encrypted: bytes | None
    ) -> Source:
        """Replace a source's config and encrypted secrets. Never touches `config_hash`.

        `config_hash` identifies *which feed this is* (docs/adr/0013); the
        identity fields are read-only (docs/adr/0014), so an edit never looks
        like a different source. Another user's source is `NotFoundError`.
        """
        result = await self._session.execute(
            text(
                "UPDATE sources SET config = CAST(:config AS jsonb),"
                " secrets_encrypted = :secrets, updated_at = now()"
                " WHERE id = :id AND user_id = :user_id"
            ),
            {
                "id": source_id,
                "user_id": self.user_id,
                "config": json.dumps(config),
                "secrets": secrets_encrypted,
            },
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")
        return await self.get(source_id)

    async def set_tags(self, source_id: uuid.UUID, tags: list[str]) -> None:
        """Replace a source's channels. Another user's source is `NotFoundError`.

        `channels` and `tags` are the same column: a channel is a tag, named
        by the reader. A set replaces; assign-across-many is `set_tags_many`.
        """
        result = await self._session.execute(
            text(
                "UPDATE sources SET tags = :tags, updated_at = now()"
                " WHERE id = :id AND user_id = :user_id"
                " AND archived_at IS NULL"
            ),
            {"id": source_id, "user_id": self.user_id, "tags": tags},
        )
        if rowcount(result) == 0:
            raise NotFoundError("source")

    async def tags_of(self, source_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        """The live sources among `source_ids` and their channels, in one query.

        A source that is gone, archived, or another user's is simply absent, so
        the caller can refuse the whole request with one 404.
        """
        if not source_ids:
            return {}
        rows = await self._session.execute(
            text(
                "SELECT id, tags FROM sources"
                " WHERE id = ANY(string_to_array(:ids, ',')::uuid[])"
                " AND user_id = :user_id AND archived_at IS NULL"
            ),
            {"ids": ",".join(str(i) for i in source_ids), "user_id": self.user_id},
        )
        return {record["id"]: list(record["tags"]) for record in rows.mappings()}

    async def set_tags_many(self, updates: dict[uuid.UUID, list[str]]) -> int:
        """Write several sources' channels in one statement; returns rows changed.

        A bulk assign over hundreds of sources would otherwise be one
        round-trip each.
        """
        if not updates:
            return 0
        result = await self._session.execute(
            text(
                "UPDATE sources AS s SET tags = u.tags, updated_at = now()"
                " FROM jsonb_to_recordset(CAST(:updates AS jsonb)) AS u(id uuid, tags text[])"
                " WHERE s.id = u.id AND s.user_id = :user_id"
                " AND s.archived_at IS NULL"
            ),
            {
                "updates": json.dumps(
                    [{"id": str(i), "tags": tags} for i, tags in updates.items()]
                ),
                "user_id": self.user_id,
            },
        )
        return rowcount(result)

    async def record_outcome(self, source_id: uuid.UUID, *, ok: bool) -> None:
        """Update fetch health after an ingest (docs/plugins.md §6).

        Three consecutive failures mark the source `failed`; one or two,
        `degraded`. A success resets the count.
        """
        await self._session.execute(
            text(
                "UPDATE source_state SET"
                " consecutive_failures ="
                "   CASE WHEN :ok THEN 0 ELSE consecutive_failures + 1 END,"
                " health = CASE WHEN :ok THEN 'ok'"
                "   WHEN consecutive_failures + 1 >= :failure_threshold THEN 'failed'"
                "   ELSE 'degraded' END"
                " WHERE source_id = ("
                "   SELECT id FROM sources WHERE id = :id AND user_id = :user_id"
                " )"
            ),
            {
                "id": source_id,
                "user_id": self.user_id,
                "ok": ok,
                "failure_threshold": SOURCE_FAILURE_THRESHOLD,
            },
        )


def _source(record: RowMapping) -> Source:
    return Source(
        id=record["id"],
        plugin_id=record["plugin_id"],
        name=record["name"],
        config=record["config"],
        tags=list(record["tags"]),
        enabled=record["enabled"],
        archived=record["archived"],
        health=record["health"],
        consecutive_failures=record["consecutive_failures"],
    )
