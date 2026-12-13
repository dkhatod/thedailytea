"""Morning-path baseline (slice F1): load_pool at representative scale.

10 sources x 200 items x 3 versions = 2,000 items / 6,000 versions seeded
with raw SQL. The real `EditionReadRepo.load_pool` must return exactly
the latest-revision version of every item, timed; the mirrored query is
EXPLAINed (ANALYZE, BUFFERS) so the plan is on the record. No index is
asserted into existence — the baseline exists so a future plan change is
a decision with numbers, not a surprise. Marked `slow`.
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.editions import EditionReadRepo
from tests.compose_fixtures import link_source, seed_profile, seed_source
from tests.support import make_user
from tests.test_pictures_api import _no_committed_row_leaks  # noqa: F401 - autouse sweep

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)
SOURCES = 10
ITEMS_PER_SOURCE = 200
VERSIONS = 3

# Mirror of the load_pool query in app/repositories/editions.py (keep in
# sync when that query changes; the timed call below uses the real one).
_POOL_SQL = """
    SELECT DISTINCT ON (i.id)
     v.id, i.id AS item_id, v.canonical_url, v.published_at,
     i.created_at, v.type, v.title, v.url, v.fetched_at, v.payload,
     ps.source_id, ps.alias
    FROM item_versions v
    JOIN items i ON i.id = v.item_id
    JOIN profile_sources ps ON ps.source_id = i.source_id AND ps.profile_id = :p
    WHERE i.user_id = :u AND ps.source_id = ANY(:ids)
    ORDER BY i.id, v.revision DESC
"""


async def test_load_pool_returns_latest_revisions_at_scale(session: AsyncSession) -> None:
    user_id = await make_user(session)
    profile_id = await seed_profile(session, user_id=user_id)
    source_ids: list[uuid.UUID] = []
    for n in range(SOURCES):
        source_id = await seed_source(session, user_id=user_id, alias=f"s{n}")
        await link_source(
            session, user_id=user_id, profile_id=profile_id, source_id=source_id, alias=f"s{n}"
        )
        source_ids.append(source_id)
    await session.execute(
        text(
            "INSERT INTO items (source_id, external_id, user_id, created_at)"
            " SELECT s.id, 'ext-' || n, s.user_id, :now - interval '2 hours'"
            " FROM sources s CROSS JOIN generate_series(1, :per) AS n"
            " WHERE s.id = ANY(:ids)"
        ),
        {"now": NOW, "per": ITEMS_PER_SOURCE, "ids": source_ids},
    )
    await session.execute(
        text(
            "INSERT INTO item_versions"
            " (item_id, user_id, type, schema_version, title, url, published_at, payload,"
            "  content_hash, content_hash_version, fetched_at, revision)"
            " SELECT i.id, i.user_id, 'article', 1, 'rev' || r,"
            " 'https://a.example/' || i.external_id, :now - interval '1 hour', '{}'::jsonb,"
            " decode(md5(i.id::text || r::text), 'hex'), 1,"
            " :now - (:versions - r) * interval '1 hour', r"
            " FROM items i CROSS JOIN generate_series(1, :versions) AS r"
            " WHERE i.user_id = :u"
        ),
        {"now": NOW, "versions": VERSIONS, "u": user_id},
    )
    await session.commit()

    start = time.perf_counter()
    pool = await EditionReadRepo(session).load_pool(
        profile_id=profile_id, user_id=user_id, source_ids=source_ids, now=NOW
    )
    elapsed_ms = (time.perf_counter() - start) * 1000

    expected = SOURCES * ITEMS_PER_SOURCE
    assert len(pool.candidates) == expected
    assert {c.title for c in pool.candidates} == {"rev3"}  # latest revision wins, every item

    plan = await session.execute(
        text(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {_POOL_SQL}"),
        {"p": profile_id, "u": user_id, "ids": source_ids},
    )
    plan_data = plan.scalar_one()[0]
    top = plan_data["Plan"]
    print(
        f"load_pool baseline: {expected} items / {expected * VERSIONS} versions, "
        f"real call {elapsed_ms:.1f} ms; EXPLAIN top node {top['Node Type']} "
        f"rows={top.get('Actual Rows')} time={plan_data['Execution Time']:.1f} ms "
        f"shared hits={top.get('Shared Hit Blocks')}"
    )
    assert top["Actual Rows"] == expected
    assert elapsed_ms < 2000
    assert plan_data["Execution Time"] < 2000
