"""The frozen pool for the compose bench: write it from the dev DB, seed it re-dated.

`--freeze-pool` copies one profile's sources, profile, items and item_versions out of the dev
DB in a **read-only** transaction into a self-contained SQL script with a `snapshot_at` header.
**No secrets, literally:** the `users` row the pool needs for its foreign keys is read for its
identity columns only (`USER_COLUMNS` -- never `username`, never `password_hash`), and the
emitted `users` row carries a placeholder name and a placeholder digest that no verifier accepts
(`POOL_USERNAME`, `POOL_PASSWORD_HASH`), so no credential and no account name from the dev DB
ever reaches `pool.sql`.

The header's `snapshot_at` is the newest `fetched_at` the pool holds -- the day the material was
live -- and the bench pins the composer's clock to it. `redate_sql` in `compose_bench_summary`
can shift every snapshot timestamp to another clock; a pinned bench has a zero shift, which is
why two runs on different days print the same paper.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from compose_bench_summary import POOL_MAGIC, Refusal  # pyrefly: ignore[missing-import]

#: The `users` SELECT the freeze runs: identity columns only. `username` and `password_hash` are
#: deliberately absent -- the pool needs a row for the FK to `profiles.user_id`, never a way in.
#: `Final` keeps it a literal string, which is what psycopg's typed `execute` requires.
USER_SELECT: Final = (
    "select id, timezone, role, onboarded_at"
    " from users where id=(select user_id from profiles where id=%s)"
)
USER_COLUMNS: tuple[str, ...] = tuple(
    part.strip() for part in USER_SELECT.split(" from ", 1)[0].removeprefix("select ").split(",")
)
#: What the pool's `users` row is called and what its digest column holds: both placeholders that
#: satisfy the table's own NOT NULL / format checks (`^[a-z0-9_]{3,24}$`, `<> 'admin'`).
POOL_USERNAME = "tdt_bench_pool"
POOL_PASSWORD_HASH = "!"  # noqa: S105 - not a credential: a digest no verifier accepts


def freeze_pool(*, pool: Path, profile: str, source_db: str) -> dict[str, int]:
    """Copy the profile's sources, profile, items and item_versions out of the dev DB.

    Read-only on the source (a read-only transaction); no secrets, no account name (see the
    module docstring). The file is a self-contained SQL script with a `snapshot_at` header (the
    newest `fetched_at` the pool holds -- its live moment, re-dated to `run_now` when seeded),
    loaded by `load_pool_file`.
    """
    import psycopg

    now = datetime.now(UTC)
    with psycopg.connect(source_db, options="-c default_transaction_read_only=on") as src:
        cur = src.cursor()
        cur.execute(USER_SELECT, (profile,))
        user = cur.fetchone()
        if user is None:
            raise Refusal(f"profile {profile} not found in the source DB")
        cur.execute(
            "select id, user_id, name, schedule, layout from profiles where id=%s", (profile,)
        )
        prof = cur.fetchone()
        if prof is None:
            raise Refusal(f"profile {profile} not found in the source DB")
        user_id = prof[1]
        cur.execute(
            "select s.id, s.user_id, s.plugin_id, s.name, s.config, s.tags, s.enabled,"
            " s.allow_external_processing, s.catalog_ref, s.display_alias, s.stated_name,"
            " s.config_hash from profile_sources ps join sources s on s.id=ps.source_id"
            " where ps.profile_id=%s order by s.id",
            (profile,),
        )
        sources = cur.fetchall()
        if not sources:
            raise Refusal(f"profile {profile} has no sources — nothing to bench")
        cur.execute(
            "select profile_id, source_id, alias, priority, muted, user_id, desk, treatment"
            " from profile_sources where profile_id=%s order by source_id",
            (profile,),
        )
        profile_sources = cur.fetchall()
        cur.execute(
            "select i.id, i.source_id, i.external_id, i.created_at, i.user_id from items i"
            " where i.user_id=%s and i.source_id in"
            " (select source_id from profile_sources where profile_id=%s) order by i.id",
            (user_id, profile),
        )
        items = cur.fetchall()
        cur.execute(
            "select v.id, v.item_id, v.type, v.schema_version, v.title, v.url, v.canonical_url,"
            " v.canonical_url_version, v.published_at, v.payload, v.content_hash,"
            " v.content_hash_version, v.fetched_at, v.user_id,"
            " row_number() over (partition by v.item_id order by v.fetched_at asc"
            " nulls first, v.id)"
            " from item_versions v"
            " where v.item_id in (select i.id from items i where i.user_id=%s and i.source_id in"
            " (select source_id from profile_sources where profile_id=%s)) order by v.id",
            (user_id, profile),
        )
        # The dev DB predates `item_versions.revision`: number each item's versions oldest-first
        # so `load_pool`'s `ORDER BY revision DESC` reads the latest, as the tree's own writer does.
        versions = cur.fetchall()

    # The pool's freshness moment is the newest fetch it holds, never the copy time: a pool
    # copied from a dev DB last fetched days ago is re-dated back to the day it was live, so a
    # raw snapshot never ages and shrinks the paper.
    snapshot = max((row[12] for row in versions if row[12] is not None), default=now)
    lines = [
        POOL_MAGIC,
        f"-- snapshot_at: {snapshot.isoformat()}",
        f"-- profile: {profile}",
        f"-- sources: {len(sources)}",
        f"-- items: {len(items)}",
        "BEGIN;",
    ]

    def emit(
        table: str, cols: Sequence[str], casts: Sequence[str], rows: Sequence[Sequence[Any]]
    ) -> None:
        for values in rows:
            exprs = [_sql_literal(value, cast) for value, cast in zip(values, casts, strict=True)]
            lines.append(
                f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join(exprs)});"  # noqa: S608
            )

    emit(
        "users",
        ("id", "username", "password_hash", "timezone", "role", "onboarded_at"),
        ("uuid", "", "", "", "", "timestamptz"),
        [(user[0], POOL_USERNAME, POOL_PASSWORD_HASH, user[1], user[2], user[3])],
    )
    emit(
        "profiles",
        ("id", "user_id", "name", "schedule", "layout"),
        ("uuid", "uuid", "", "jsonb", "jsonb"),
        [prof],
    )
    emit(
        "sources",
        (
            "id",
            "user_id",
            "plugin_id",
            "name",
            "config",
            "tags",
            "enabled",
            "allow_external_processing",
            "catalog_ref",
            "display_alias",
            "stated_name",
            "config_hash",
        ),
        ("uuid", "uuid", "", "", "jsonb", "text[]", "bool", "bool", "", "", "", ""),
        sources,
    )
    emit(
        "profile_sources",
        ("profile_id", "source_id", "alias", "priority", "muted", "user_id", "desk", "treatment"),
        ("uuid", "uuid", "", "int", "bool", "uuid", "", ""),
        profile_sources,
    )
    emit(
        "items",
        ("id", "source_id", "external_id", "created_at", "user_id"),
        ("uuid", "uuid", "", "timestamptz", "uuid"),
        items,
    )
    emit(
        "item_versions",
        (
            "id",
            "item_id",
            "type",
            "schema_version",
            "title",
            "url",
            "canonical_url",
            "canonical_url_version",
            "published_at",
            "payload",
            "content_hash",
            "content_hash_version",
            "fetched_at",
            "user_id",
            "revision",
        ),
        (
            "uuid",
            "uuid",
            "",
            "int",
            "",
            "",
            "",
            "int",
            "timestamptz",
            "jsonb",
            "bytea",
            "int",
            "timestamptz",
            "uuid",
            "int",
        ),
        versions,
    )
    lines.append("COMMIT;")
    pool.parent.mkdir(parents=True, exist_ok=True)
    tmp = pool.with_suffix(".sql.tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(pool)
    return {"sources": len(sources), "items": len(items), "versions": len(versions)}


def _sql_literal(value: Any, cast: str) -> str:
    """A parameter-exact SQL literal; JSON, arrays and bytea are cast from their text form."""
    if value is None:
        return f"NULL::{cast}" if cast else "NULL"
    if cast == "jsonb":
        value = json.dumps(value, sort_keys=True)
    elif cast == "bytea":
        value = "\\x" + bytes(value).hex()
    elif cast == "text[]":
        value = "{" + ",".join(_quote_array(str(v)) for v in value) + "}"
    elif isinstance(value, datetime):
        value = value.isoformat()
    return f"{_quote(str(value))}::{cast}" if cast else _quote(str(value))


def _quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _quote_array(text: str) -> str:
    if text == "" or any(ch in text for ch in ',"{} \\'):
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return text
