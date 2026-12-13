"""Read state: what of today's paper the reader has read (reader-rebuild-design.md Persistence).

**Written before the implementation** (TDD). Marked `slow`: real Postgres.

Contract under test:

- Read state is per edition, not per article forever: the same item may lead
  tomorrow's paper and reading it today must not mark tomorrow read.
- Marking is idempotent, and unmarking is allowed.
- An item that is not on that edition cannot be marked, and another reader's
  edition is 404 — never "forbidden".
- `item_reads` does not reference `item_versions`, so it is deliberately NOT in
  the retention registry: it dies with the edition rather than pinning text.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import tokens
from app.core.retention import RETENTION_REGISTRY
from app.db import Database
from app.main import create_app
from app.services.compose import ComposeService
from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import app_settings, make_user

pytestmark = pytest.mark.slow

COOKIE = "tdt_session"
NOW = datetime(2026, 10, 18, 6, 0, tzinfo=UTC)
_CREATED: list[uuid.UUID] = []

_SWEEP = (
    "DELETE FROM item_reads WHERE user_id = ANY(:ids)",
    # `profile_item_seen` pins items, so it goes before them.
    "DELETE FROM profile_item_seen WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_cuts WHERE user_id = ANY(:ids)",
    "DELETE FROM edition_items WHERE user_id = ANY(:ids)",
    "DELETE FROM editions WHERE user_id = ANY(:ids)",
    # A paper pins its owner, so it goes before the user.
    "DELETE FROM profiles WHERE user_id = ANY(:ids)",
    "DELETE FROM item_versions WHERE user_id = ANY(:ids)",
    "DELETE FROM items WHERE user_id = ANY(:ids)",
    # `profile_sources` pins sources, exactly as `profile_item_seen` pins items.
    "DELETE FROM profile_sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sources WHERE user_id = ANY(:ids)",
    "DELETE FROM sessions WHERE user_id = ANY(:ids)",
    "DELETE FROM users WHERE id = ANY(:ids)",
)


@pytest.fixture()
async def database() -> AsyncIterator[Database]:
    db = Database(app_settings())
    try:
        yield db
    finally:
        await db.dispose()


@pytest.fixture()
async def client(database: Database, session: AsyncSession) -> AsyncIterator[httpx.AsyncClient]:
    app = create_app(app_settings())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    await app.state.engine.dispose()
    # Sources have no cascade from users, so every table goes before the user.
    await session.rollback()
    if _CREATED:
        for statement in _SWEEP:
            await session.execute(text(statement), {"ids": _CREATED})
        _CREATED.clear()
    await session.commit()


async def _reader(client: httpx.AsyncClient, session: AsyncSession) -> uuid.UUID:
    user_id = await make_user(session, username=f"t{uuid.uuid4().hex[:12]}", password="abcd")
    raw, digest = tokens.new_session_token()
    await session.execute(
        text(
            "INSERT INTO sessions (user_id, token_hash, expires_at)"
            " VALUES (:u, CAST(:h AS bytea), :e)"
        ),
        {"u": user_id, "h": digest, "e": datetime.now(UTC) + timedelta(days=1)},
    )
    await session.commit()
    client.cookies.set(COOKIE, raw)
    _CREATED.append(user_id)
    return user_id


async def _composed(session: AsyncSession, user_id: uuid.UUID) -> tuple[uuid.UUID, list[uuid.UUID]]:
    """A real composed edition and the item ids on it."""
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    # Two stories, because the widened record's own falsifiers need two rows on one edition:
    # one opened, one seen unopened. The pin below was one item and stays valid either way.
    for order in (1, 2):
        await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"r{uuid.uuid4().hex[:8]}",
            title=f"Story {order}",
            url=f"https://a.example/{uuid.uuid4().hex[:8]}",
            published_at=NOW - timedelta(hours=order),
        )
    await session.commit()
    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    rows = await session.execute(
        text(
            "SELECT v.item_id FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :e ORDER BY ei.position"
        ),
        {"e": edition_id},
    )
    return edition_id, [row[0] for row in rows]


async def test_marking_read_is_idempotent_and_listable(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    assert items, "the composed edition should carry at least one item"

    first = await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    assert first.status_code == 204
    again = await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    assert again.status_code == 204

    listed = await client.get(f"/v1/editions/{edition_id}/reads")
    assert listed.status_code == 200
    assert listed.json()["items"] == [str(items[0])]


async def test_a_story_can_be_marked_unread_again(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})

    removed = await client.delete(f"/v1/editions/{edition_id}/reads/{items[0]}")
    assert removed.status_code == 204
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).json()["items"] == []


async def test_an_item_that_is_not_on_the_edition_cannot_be_marked(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, _items = await _composed(session, user_id)

    response = await client.post(
        f"/v1/editions/{edition_id}/reads", json={"item_id": str(uuid.uuid4())}
    )

    assert response.status_code == 404


async def test_another_readers_edition_is_not_there(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    first = await _reader(client, session)
    edition_id, items = await _composed(session, first)

    client.cookies.clear()
    await _reader(client, session)

    assert (await client.get(f"/v1/editions/{edition_id}/reads")).status_code == 404
    marked = await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    assert marked.status_code == 404


async def test_read_state_requires_a_session(client: httpx.AsyncClient) -> None:
    edition_id = uuid.uuid4()
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).status_code == 401


def test_read_state_does_not_pin_item_versions() -> None:
    # It references items and editions, so it dies with the paper instead of
    # stopping retention from pruning text.
    assert "item_reads" not in RETENTION_REGISTRY


# --- the widened record (ADR-0096 amendment 1 §2, §3.2, §4.1) ----------------
#
# Every act the owner named is one monotonic merge into the row `item_reads` already keys, so a
# duplicate, a retry or an out-of-order write cannot corrupt the memory. Written before the
# implementation (TDD), against the DDL in the amendment and the one `PUT` that carries every
# signal.


async def _row(
    session: AsyncSession, user_id: uuid.UUID, edition_id: uuid.UUID, item_id: uuid.UUID
) -> dict[str, object] | None:
    """The stored act row, read directly: the record is the fact under test."""
    result = await session.execute(
        text(
            "SELECT read_at, seen_at, passed_at, depth_bp, dismissed_at FROM item_reads"
            " WHERE user_id = :u AND edition_id = :e AND item_id = :i"
        ),
        {"u": user_id, "e": edition_id, "i": item_id},
    )
    row = result.mappings().first()
    return dict(row) if row is not None else None


async def test_depth_rises_and_never_falls(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """2000 → 9500 → 4000 leaves 9500: the measure is monotonic, so a retry cannot lower it."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})

    for depth in (2000, 9500, 4000):
        answered = await client.put(
            f"/v1/editions/{edition_id}/reads/{items[0]}",
            json={"opened": True, "depth_bp": depth},
        )
        assert answered.status_code == 204

    row = await _row(session, user_id, edition_id, items[0])
    assert row is not None
    assert row["read_at"] is not None
    assert row["depth_bp"] == 9500


async def test_a_page_pass_shows_no_open(client: httpx.AsyncClient, session: AsyncSession) -> None:
    """A page seen unopened writes a row, and that row is not an open: the list must not show it."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)

    answered = await client.put(f"/v1/editions/{edition_id}/reads/{items[0]}", json={"seen": True})
    assert answered.status_code == 204

    row = await _row(session, user_id, edition_id, items[0])
    assert row is not None
    assert row["seen_at"] is not None
    assert row["read_at"] is None
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).json()["items"] == []


async def test_a_quick_leave_is_a_pass(client: httpx.AsyncClient, session: AsyncSession) -> None:
    """Ten seconds beats 100%: a pass is stored even when the depth says the piece was read."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}",
        json={"opened": True, "depth_bp": 10000},
    )

    answered = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}", json={"passed": True}
    )
    assert answered.status_code == 204

    row = await _row(session, user_id, edition_id, items[0])
    assert row is not None
    assert row["passed_at"] is not None
    assert row["depth_bp"] == 10000
    # The finish predicate is derived, and a pass overrides it: this row is not a finish.
    assert row["passed_at"] is not None


async def test_a_dismissal_is_first_write_and_survives_a_forget(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The reader's word is a first-write fact, and 'Forget what I opened' leaves it alone."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    await client.post(f"/v1/editions/{edition_id}/reads", json={"item_id": str(items[0])})
    await client.put(f"/v1/editions/{edition_id}/reads/{items[0]}", json={"dismissed": True})
    first = await _row(session, user_id, edition_id, items[0])
    assert first is not None and first["dismissed_at"] is not None

    await client.put(f"/v1/editions/{edition_id}/reads/{items[0]}", json={"dismissed": True})
    assert await _row(session, user_id, edition_id, items[0]) == first

    assert (await client.delete("/v1/reads")).status_code == 204

    kept = await _row(session, user_id, edition_id, items[0])
    assert kept is not None
    # The reading is gone; the refusal stays, so the piece stays retired.
    assert kept["dismissed_at"] is not None
    assert kept["read_at"] is None
    assert kept["depth_bp"] == 0


async def test_forget_keeps_passes_and_drops_a_row_with_nothing_left(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Forget clears reads, depth and passes; a pass (seen) survives, an empty row does not."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    assert len(items) >= 2, "the composed edition should carry two items"
    opened, seen = items[0], items[1]
    await client.put(
        f"/v1/editions/{edition_id}/reads/{opened}", json={"opened": True, "depth_bp": 8000}
    )
    await client.put(f"/v1/editions/{edition_id}/reads/{seen}", json={"seen": True})

    assert (await client.delete("/v1/reads")).status_code == 204

    assert await _row(session, user_id, edition_id, opened) is None
    kept = await _row(session, user_id, edition_id, seen)
    assert kept is not None
    assert kept["seen_at"] is not None
    # Forget is absolute, so a second call is still 204 and changes nothing.
    assert (await client.delete("/v1/reads")).status_code == 204
    assert await _row(session, user_id, edition_id, seen) == kept


async def test_a_stale_generation_write_cannot_recreate_forgotten_reads(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice D fence: an act issued before a forget (old generation) is
    dropped after it; a fresh-generation open records normally."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    detail = (await client.get(f"/v1/editions/{edition_id}")).json()
    assert detail["read_generation"] == 0

    assert (
        await client.put(
            f"/v1/editions/{edition_id}/reads/{items[0]}",
            json={"opened": True, "generation": 0},
        )
    ).status_code == 204
    assert (await client.delete("/v1/reads")).status_code == 204
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).json()["items"] == []

    # The in-flight replay of the pre-forget write: valid edition, dropped act.
    stale = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}",
        json={"opened": True, "depth_bp": 9000, "generation": 0},
    )
    assert stale.status_code == 204
    assert (await client.get(f"/v1/editions/{edition_id}/reads")).json()["items"] == []
    assert await _row(session, user_id, edition_id, items[0]) is None

    fresh_detail = (await client.get(f"/v1/editions/{edition_id}")).json()
    assert fresh_detail["read_generation"] == 1
    fresh = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[1]}",
        json={"seen": True, "generation": 1},
    )
    assert fresh.status_code == 204
    assert await _row(session, user_id, edition_id, items[1]) is not None


async def test_a_paper_forget_fences_stale_writes_for_that_paper(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice D fence, per-paper forget: replaying a pre-forget act for an
    edition of the forgotten paper cannot recreate its reads."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    profile_id = await session.scalar(
        text("SELECT profile_id FROM editions WHERE id = :e"), {"e": edition_id}
    )
    await session.commit()
    assert (
        await client.put(
            f"/v1/editions/{edition_id}/reads/{items[0]}",
            json={"opened": True, "generation": 0, "paper_generation": 0},
        )
    ).status_code == 204
    assert (await client.delete(f"/v1/profiles/{profile_id}/memory")).status_code == 204
    detail = (await client.get(f"/v1/editions/{edition_id}")).json()
    assert (detail["read_generation"], detail["paper_generation"]) == (0, 1)
    stale = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}",
        json={"opened": True, "depth_bp": 9000, "generation": 0, "paper_generation": 0},
    )
    assert stale.status_code == 204
    assert await _row(session, user_id, edition_id, items[0]) is None


async def test_a_paper_forget_does_not_fence_the_other_papers_acts(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice D4 refinement: a per-paper forget bumps only that paper's
    scope. An in-flight act on another paper's edition, issued under the
    pre-forget generations, still records."""
    user_id = await _reader(client, session)
    edition_a, _items_a = await _composed(session, user_id)
    edition_b, items_b = await _composed(session, user_id)
    profile_a = await session.scalar(
        text("SELECT profile_id FROM editions WHERE id = :e"), {"e": edition_a}
    )
    await session.commit()

    first = await client.put(
        f"/v1/editions/{edition_b}/reads/{items_b[0]}",
        json={"opened": True, "depth_bp": 1000, "generation": 0, "paper_generation": 0},
    )
    assert first.status_code == 204
    assert (await client.delete(f"/v1/profiles/{profile_a}/memory")).status_code == 204

    replay = await client.put(
        f"/v1/editions/{edition_b}/reads/{items_b[0]}",
        json={"opened": True, "depth_bp": 9000, "generation": 0, "paper_generation": 0},
    )
    assert replay.status_code == 204
    row = await _row(session, user_id, edition_b, items_b[0])
    assert row is not None and row["depth_bp"] == 9000


async def test_an_act_on_a_twice_printed_item_is_one_row_not_a_500(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Slice D/D1 (QA): the same version printed in two sections (front +
    latest) is still one read row per item; recording an act on it must
    not raise CardinalityViolation from duplicate conflict rows."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    version_id = await session.scalar(
        text(
            "SELECT item_version_id FROM edition_items"
            " WHERE edition_id = :e AND item_version_id IN"
            " (SELECT id FROM item_versions WHERE item_id = :i) LIMIT 1"
        ),
        {"e": edition_id, "i": items[0]},
    )
    await session.execute(
        text(
            "INSERT INTO edition_items (edition_id, user_id, section_key, position,"
            " item_version_id, display, reasons, page, row, col, col_span, row_span,"
            " block_key, role, part, parts, block_start, block_end, continues_on_page,"
            " continued_from_page, lines)"
            " SELECT edition_id, user_id, 'latest-duplicate', 99, item_version_id, display,"
            " reasons, page, row, col, col_span, row_span, 'latest-duplicate', role, part, parts,"
            " block_start, block_end, continues_on_page, continued_from_page, lines"
            " FROM edition_items WHERE edition_id = :e AND item_version_id = :v LIMIT 1"
        ),
        {"e": edition_id, "v": version_id},
    )
    await session.commit()

    seen = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}", json={"seen": True}
    )
    assert seen.status_code == 204, seen.text
    opened = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}", json={"opened": True}
    )
    assert opened.status_code == 204, opened.text
    row = await _row(session, user_id, edition_id, items[0])
    assert row is not None and row["seen_at"] is not None and row["read_at"] is not None


async def test_forget_keeps_the_other_readers_rows(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Forget is one reader's act: another reader's edition keeps its own record."""
    first = await _reader(client, session)
    first_edition, first_items = await _composed(session, first)
    await client.put(
        f"/v1/editions/{first_edition}/reads/{first_items[0]}",
        json={"opened": True, "depth_bp": 7000},
    )
    client.cookies.clear()
    other = await _reader(client, session)

    assert (await client.delete("/v1/reads")).status_code == 204

    kept = await _row(session, first, first_edition, first_items[0])
    assert kept is not None
    assert kept["read_at"] is not None
    assert kept["depth_bp"] == 7000
    assert other != first


async def test_a_depth_write_before_its_open_is_dropped_not_raised(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Depth extends a record that already accrues; it does not create one, or break a read."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)

    answered = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}", json={"depth_bp": 6000}
    )

    assert answered.status_code == 204
    assert await _row(session, user_id, edition_id, items[0]) is None


async def test_another_edition_is_404_for_a_depth_write(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """Another reader's edition is 404 for the widened write too, never 403 and never a row."""
    first = await _reader(client, session)
    edition_id, items = await _composed(session, first)
    client.cookies.clear()
    other = await _reader(client, session)

    refused = await client.put(
        f"/v1/editions/{edition_id}/reads/{items[0]}",
        json={"opened": True, "depth_bp": 5000},
    )

    assert refused.status_code == 404
    assert await _row(session, other, edition_id, items[0]) is None
    assert await _row(session, first, edition_id, items[0]) is None


async def test_an_item_not_on_the_edition_cannot_record_an_act(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    user_id = await _reader(client, session)
    edition_id, _items = await _composed(session, user_id)

    refused = await client.put(
        f"/v1/editions/{edition_id}/reads/{uuid.uuid4()}",
        json={"opened": True, "depth_bp": 5000},
    )

    assert refused.status_code == 404


async def test_a_body_that_states_no_act_or_an_out_of_bounds_depth_is_refused(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """A request that states no act, or a depth outside 0…10000, cannot answer honestly."""
    user_id = await _reader(client, session)
    edition_id, items = await _composed(session, user_id)
    path = f"/v1/editions/{edition_id}/reads/{items[0]}"

    assert (await client.put(path, json={})).status_code == 422
    assert (await client.put(path, json={"opened": True, "depth_bp": 10001})).status_code == 422
    assert (await client.put(path, json={"opened": True, "depth_bp": -1})).status_code == 422
