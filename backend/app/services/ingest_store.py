"""Turning fetched items into version rows, and writing the ones that changed.

Split out of `ingest.py` when the picture-size budget needed a home: the run orchestration
(fetch a source, count what it saw, record an outcome) and this (the version diff and the
insert) are two jobs, and the second is where a picture's real size is recorded.

`content_hash` is computed from what the *source* said, before this module adds a picture's
size, so recording a size never makes an unchanging item look changed.
"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any, cast

from app.core.ingest_versions import content_hash, should_insert_version
from app.core.sources.canonical import CANONICAL_URL_VERSION, canonical_url
from app.repositories.pool import PoolRepository
from app.services.picture_sizes import HeaderBudget, fill_changed

# `content_hash_version` on item_versions: bump when STABLE_FIELDS changes.
# why: paywall joined the allowlist (docs/plugins.md); printability changes append a version · docs/plugins.md
# printability now appends a version; an item stored before this lands gets one
# extra version on its next fetch, which is the only way an append-only store
# can pick the claim up.
# 4: `topics` and `coverage` joined the allowlist (DK0557); same one-extra-version cost.
# 5: `open_at` joined the allowlist; a destination change is a new item version.
# why: CONTENT_HASH_VERSION 9 adds Taizen art fields artwork/clear_art/art/logo · docs/plugins.md
CONTENT_HASH_VERSION = 9


def version_row(raw: dict[str, Any]) -> dict[str, Any]:
    """One version row from a fetched item. The pool owns the SQL."""
    title = raw.get("title") or None
    url = raw.get("url") or None
    published_at = raw.get("published_at")
    hashed = {
        **raw["payload"],
        "type": raw["type"],
        "schema_version": raw["schema_version"],
        "title": title,
        "url": url,
        "payload_published_at": raw["payload"].get("published_at"),
        "published_at": published_at.isoformat() if published_at else None,
    }
    canonical = canonical_url(url)
    return {
        "external_id": raw["external_id"].strip(),
        "type": raw["type"],
        "schema_version": raw["schema_version"],
        "title": title,
        "url": url,
        "canonical_url": canonical,
        "canonical_url_version": CANONICAL_URL_VERSION if canonical else None,
        "published_at": published_at,
        "payload": raw["payload"],
        "content_hash": content_hash(hashed),
        "content_hash_version": CONTENT_HASH_VERSION,
    }


async def store_batch(
    pool: PoolRepository,
    source_id: uuid.UUID,
    rows: list[dict[str, Any]],
    fetched_at: dt.datetime,
    pictures: HeaderBudget | None = None,
    *,
    fence: tuple[int, str, int] | None = None,
    source_run_id: int | None = None,
) -> int:
    """Write the run's changed versions; returns how many were appended.

    `fence` is the delivering job attempt `(job_id, worker, attempt)`: a
    stale attempt (reaped and reclaimed meanwhile) stores nothing, so its
    delayed duplicate cannot become current. The check runs after the
    fetch and picture probes, at store time, never before them.

    Three round trips for the whole run: resolve every identity, read every
    latest hash, insert the changed versions in one executemany. The version
    diff is `should_insert_version` from `app.core.ingest_versions`, the same
    rule the per-item path used. `pictures` states sizes from a range read and nothing more
    (ADR-0136): the ingest records the file's own size and writes the version fast. The decode —
    the whole file, the `contrast` the page needs to tell a plate that paints from one that does
    not (DK0402), the subject, the cut-out — is the worker's background and first-edition pass,
    off the reader's path; the page reads it from the store on the way to the facts builder.
    """
    if not rows:
        return 0
    item_ids = await pool.resolve_item_ids(source_id, [row["external_id"] for row in rows])
    latest = await pool.latest_hashes([item_ids[row["external_id"]] for row in rows])
    changed = [
        {**row, "item_id": item_ids[row["external_id"]], "fetched_at": fetched_at}
        for row in rows
        if should_insert_version(
            new_hash=row["content_hash"],
            latest_hash=latest.get(item_ids[row["external_id"]]),
        )
    ]
    if pictures is not None:
        # Only the rows about to be inserted: an unchanged item already states its sizes.
        # The ingest records the size and nothing more (ADR-0136); the decode is the worker's.
        await fill_changed(changed, pictures)
    if not changed:
        return 0
    if fence is not None and not await pool.attempt_is_current(fence):
        return 0
    # Serialize against competing stores for the same items: lock in stable
    # order, re-read the heads, and only then assign revisions and insert.
    # A concurrent identical batch that committed first leaves nothing here.
    changed_ids = [cast(uuid.UUID, row["item_id"]) for row in changed]
    await pool.lock_items(sorted(set(changed_ids)))
    heads = await pool.head_revisions(changed_ids)
    still = [
        row
        for row in changed
        if should_insert_version(
            new_hash=cast(bytes, row["content_hash"]),
            latest_hash=heads.get(cast(uuid.UUID, row["item_id"]), (None, 0))[0],
        )
    ]
    next_revision: dict[uuid.UUID, int] = {}
    for row in still:
        item_id = cast(uuid.UUID, row["item_id"])
        if item_id not in next_revision:
            next_revision[item_id] = heads.get(item_id, (None, 0))[1]
        next_revision[item_id] += 1
        row["revision"] = next_revision[item_id]
        row["source_run_id"] = source_run_id
    await pool.insert_versions(still)
    return len(still)
