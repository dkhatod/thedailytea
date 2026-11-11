"""The intent engine's rows, persisted (ADR-0087, TASK-DK0342).

Falsifier 5 of the brief: *persistence goes through the real write path, not a dict
compare — a placement the database refuses is not a placement.* So these tests read a
database, are marked `slow`, and live here rather than in `test_compose_intent.py`,
which owns the decisions and no rows.

Three claims, each with the check that would catch it:

1. **A shared page persists two stories, each against its own body.** The reviewer's
   probe stopped at the adapter's output ("A, A"); this reads the two rows back and
   follows each range into its own item's stored body.
2. **The close page persists.** A plan page with counts and no regions used to write no
   row, so the production edition ended one sheet before the plan and `page_count` was
   short. Now the row exists and the column agrees with the plan.
3. **The rows the adapter builds are rows the database takes.** The close row is a unit
   of its own (`<item>#close`, part 1 of 1) because a second `part` of a printed story
   would be refused (`UNIQUE (edition_id, item_version_id, block_key, part)`), and the
   role is one the schema knows — `edition_items_role_known` has no `close`.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 11, 12, 0, tzinfo=UTC)

#: The paper the intent engine plans. One section, so the plan is the day's material.
LAYOUT: dict[str, Any] = {
    "schema": 3,
    "name": "test",
    "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
}


async def _paper(session: AsyncSession, *, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    """A profile that composes with the intent engine, and one source it reads."""
    profile = await seed_profile(session, user_id=user_id, layout=LAYOUT)
    source_id = await seed_source(session, user_id=user_id, alias="alpha", tags=())
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    await session.execute(
        text("UPDATE profiles SET composer = 'intent' WHERE id = :p"), {"p": profile}
    )
    return profile, source_id


async def _stories(
    session: AsyncSession, *, user_id: uuid.UUID, source_id: uuid.UUID, count: int
) -> list[uuid.UUID]:
    """`count` six-block stories, each a whole page of its own before it is shared."""
    versions: list[uuid.UUID] = []
    for index in range(count):
        _, version = await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=f"story-{index}",
            title=f"Story {index}",
            url=f"https://example.invalid/{index}",
            published_at=NOW,
            payload={
                "body": [
                    {
                        "kind": "paragraph",
                        "text": f"Paragraph {block} of story {index}, long enough to be a "
                        "real paragraph of prose on a printed page.",
                    }
                    for block in range(6)
                ]
            },
        )
        versions.append(version)
    return versions


async def _rows(session: AsyncSession, edition_id: uuid.UUID) -> list[dict[str, Any]]:
    """Every stored placement of one edition, in the reader's own order."""
    found = await session.execute(
        text(
            "SELECT section_key, position, item_version_id, page, row, col, col_span,"
            " row_span, block_key, role, part, parts, block_start, block_end,"
            " continues_on_page, continued_from_page, display, reasons"
            " FROM edition_items WHERE edition_id = :e ORDER BY page, row"
        ),
        {"e": edition_id},
    )
    return [dict(entry) for entry in found.mappings().all()]


async def test_a_shared_page_persists_both_stories_and_the_close_page_closes(
    session: AsyncSession,
) -> None:
    """The production path, end to end: `ComposeService.compose` then read the rows back."""
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, source_id = await _paper(session, user_id=user)
    versions = await _stories(session, user_id=user, source_id=source_id, count=4)
    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    stored = (
        await session.execute(
            text(
                "SELECT page_count, composer_plan, composer_reasons FROM editions WHERE id = :e"
            ),
            {"e": edition_id},
        )
    ).mappings().one()
    plan = stored["composer_plan"]
    pages = plan["pages"]

    # 2 · the close page is drawn: the sheet the plan says the edition ends on is a
    # stored page, and it is the last one. Before this, it was missing from the rows.
    rows = await _rows(session, edition_id)
    drawn = sorted({entry["page"] for entry in rows}, key=lambda label: (label[0], int(label[1:])))
    assert stored["page_count"] == len(drawn)
    close = next(page for page in pages if page.get("role") == "close")
    assert close.get("regions") in (None, [])
    assert drawn[-1] == close["folio"]["label"], "nothing is drawn after the close page"
    on_the_last_sheet = [entry for entry in rows if entry["page"] == drawn[-1]]
    assert len(on_the_last_sheet) == 1
    closing = on_the_last_sheet[0]
    assert closing["role"] == "main", "the schema has no `close` role to store"
    assert closing["block_key"].endswith("#close")
    assert (closing["part"], closing["parts"]) == (1, 1)
    assert closing["display"]["brief"]["headline"] == "This edition"
    assert closing["display"]["brief"]["text"] == (
        f"{close['counts']['edition_pages']} pages · {close['counts']['blocks']} source blocks"
        f" · {close['counts']['held']} held"
    )

    # 1 · a page that prints two stories persists two stories, in reading order, each
    # range inside its own body. The reviewer's probe saw A, A at the adapter; this is
    # the row the reader would have been handed.
    shared = next(page for page in pages if len(page.get("regions") or ()) > 1)
    label = shared["folio"]["label"]
    named = [
        str(region["item"])
        for region in shared["regions"]
        if isinstance(region.get("item"), str)
    ]
    assert named, "the fixture must print a story that opens on another story's page"
    page_rows = [entry for entry in rows if entry["page"] == label]
    printed = {str(entry["item_version_id"]) for entry in page_rows}
    assert printed == {str(shared["item"]), *named}, (
        "each region's own story is on the page, and no story twice"
    )
    bodies: dict[uuid.UUID, int] = {}
    for version in versions:
        body = (
            await session.execute(
                text(
                    "SELECT jsonb_array_length(payload -> 'body') AS blocks"
                    " FROM item_versions WHERE id = :v"
                ),
                {"v": version},
            )
        ).scalar_one()
        bodies[version] = int(body)
    for entry in page_rows:
        version = entry["item_version_id"]
        if entry["block_key"].endswith("#close"):
            continue
        assert 0 <= entry["block_start"] <= entry["block_end"] < bodies[version], (
            f"{entry['block_key']} prints {entry['block_start']}..{entry['block_end']} of a "
            f"{bodies[version]}-block body"
        )


async def _write_plan(
    session: AsyncSession,
    *,
    plan: dict[str, Any],
    profile: uuid.UUID,
    user: uuid.UUID,
    cands: list[Any],
    length: int,
    number: int = 1,
) -> tuple[uuid.UUID, list[Any], list[dict[str, Any]]]:
    """Write one plan through the real writer and hand back what it made.

    `write_edition` is the function the worker calls, so a row the database refuses fails
    here and not in production.
    """
    from app.composition.layout import geometry_from_layout, type_spec_from_layout
    from app.repositories.editions import EditionWriteRepo
    from app.services.compose import Composed
    from app.services.edition_writer import write_edition
    from app.services.plan_rows import placements_and_rows

    geometry = geometry_from_layout({})
    type_spec = type_spec_from_layout({})
    edition_id = uuid.uuid4()
    cand_by_version = {cand.ref.item_version_id: cand for cand in cands}
    points, item_rows = placements_and_rows(
        engine="intent",
        plan=plan,
        origins={str(version): list(range(length)) for version in cand_by_version},
        lengths={str(version): length for version in cand_by_version},
        cand_by_version=cand_by_version,
        edition_id=edition_id,
        user_id=user,
        geometry=geometry,
        type_spec=type_spec,
    )
    composed = Composed(
        edition_id=edition_id,
        profile_id=profile,
        user_id=user,
        number=number,
        local_date=NOW.date(),
        composed_at=NOW,
        trigger="manual",
        frozen_layout={"schema": 3, "name": "test", "sections": []},
        frozen_sources={},
        composer_version="intent/1",
        composer_plan=plan,
        composer_reasons=(),
        item_rows=item_rows,
        cut_rows=[],
        seen_rows=[],
        window_cuts=0,
        seen_cuts=0,
        page_count=max(1, len({point.page for point in points})),
        ceiling_cuts=0,
        geometry=geometry.to_json(),
        type_spec=type_spec.to_json(),
    )
    await write_edition(EditionWriteRepo(session), composed)
    return edition_id, points, item_rows


async def test_the_adapters_rows_are_rows_the_database_takes(session: AsyncSession) -> None:
    """Falsifier 5 on the fix itself: a refused row would fail here, not in production.

    Two rules a plausible version of the close row would break, and neither is visible in
    a dict compare: `edition_items_role_known` (the schema has no `close`) and
    `UNIQUE (edition_id, item_version_id, block_key, part)` (a second part 1 of a story
    that already printed is refused). The rows go through `write_edition` — the function
    the worker calls — and come back out of the table.
    """
    from app.repositories.editions import EditionReadRepo
    from app.services.compose_intent import INTENT_ENGINE

    user = await make_user(session)
    profile, source_id = await _paper(session, user_id=user)
    [version] = await _stories(session, user_id=user, source_id=source_id, count=1)
    pool = await EditionReadRepo(session).load_pool(
        profile_id=profile, user_id=user, source_ids=[source_id], now=NOW
    )
    assert [cand.ref.item_version_id for cand in pool.candidates] == [version]
    # The story prints whole on page 1 (part 1 of 1), and the edition ends on page 2.
    first = str(version)
    plan: dict[str, Any] = {
        "schema": 1,
        "pages": [
            {
                "number": 1,
                "item": first,
                "role": "front",
                "regions": [
                    {
                        "role": "lead",
                        "span": 12,
                        "blocks": {
                            "title": "Story 0",
                            "source": "alpha",
                            "body": [
                                {"kind": "paragraph", "block": block} for block in range(6)
                            ],
                        },
                        "ranges": [],
                    }
                ],
            },
            {
                "number": 2,
                "item": first,
                "role": "close",
                "regions": [],
                "counts": {"edition_pages": 1, "blocks": 6, "held": 0},
            },
        ],
    }
    edition_id, points, item_rows = await _write_plan(
        session,
        plan=plan,
        profile=profile,
        user=user,
        cands=pool.candidates,
        length=6,
    )
    assert [(point.page, point.part) for point in points] == [("A1", 1), ("A2", 1)], (
        "the story, then the sheet the edition ends on"
    )
    assert {row["block_key"] for row in item_rows} == {first, f"{first}#close"}
    await session.commit()

    stored = await _rows(session, edition_id)
    assert [entry["block_key"] for entry in stored] == [first, f"{first}#close"], (
        "two rows for one story: the page, and the page the edition ends on"
    )
    closing = stored[1]
    assert closing["role"] == "main" and closing["part"] == 1
    assert (closing["block_start"], closing["block_end"]) == (6, 6)
    assert closing["display"]["brief"]["headline"] == "This edition"
    assert closing["reasons"][0]["code"] == "edition-ends"
    assert INTENT_ENGINE == "intent"


# --- the plan's index rows reach the reader (TASK-DK0351) --------------------


async def test_the_api_states_the_plans_index_rows_or_none(session: AsyncSession) -> None:
    """Falsifier 1: the endpoint carries the plan's count, and `null` when the plan has none.

    The count is the **plan's** (`pages[].index.rows`, from `inside_line.py`), never the API's
    arithmetic: the sheet draws inside what the composer charged, and a second computation
    here would be the author `TASK-DK0351` removed.
    """
    from app.api.v1.editions import get_edition
    from app.core.auth.service import AuthenticatedUser
    from app.repositories.editions import EditionReadRepo
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, source_id = await _paper(session, user_id=user)
    [version] = await _stories(session, user_id=user, source_id=source_id, count=1)
    reader = AuthenticatedUser(id=user, username="index", role="user")

    # A · an edition the **legacy** engine wrote: it carries no plan at all, so it states no
    # count and the sheet counts the rows itself. `null`, not a guess.
    legacy = await seed_profile(session, user_id=user, layout=LAYOUT)
    await link_source(
        session, user_id=user, profile_id=legacy, source_id=source_id, alias="alpha"
    )
    quiet = await ComposeService(session).compose(legacy, now=NOW, trigger="manual")
    await session.commit()
    answer = json.loads(bytes((await get_edition(
        edition_id=quiet, session=session, user=reader
    )).body))
    assert answer["plan_index_rows"] is None

    # B · an edition whose plan states the count (the planned path, the shape `contents.attach`
    # writes): the endpoint publishes the plan's number untouched.
    first = str(version)
    plan: dict[str, Any] = {
        "schema": 1,
        "pages": [
            {
                "number": 1,
                "item": first,
                "role": "front",
                "regions": [
                    {
                        "role": "lead",
                        "span": 12,
                        "blocks": {
                            "title": "Story 0",
                            "source": "alpha",
                            "body": [{"kind": "paragraph", "block": 0}],
                        },
                        "ranges": [],
                    }
                ],
            },
            {
                "number": 2,
                "item": first,
                "role": "index",
                "regions": [],
                # The record `contents.contents_for` puts on the index sheet.
                "index": {"rows": 3, "showing": 9, "more": 1},
            },
        ],
    }
    pool = await EditionReadRepo(session).load_pool(
        profile_id=profile, user_id=user, source_ids=[source_id], now=NOW
    )
    edition_id, _, _ = await _write_plan(
        session,
        plan=plan,
        profile=profile,
        user=user,
        cands=pool.candidates,
        length=6,
        number=2,  # the engine's own edition already took 1 on this paper
    )
    await session.commit()
    answer = json.loads(bytes((await get_edition(
        edition_id=edition_id, session=session, user=reader
    )).body))
    assert answer["plan_index_rows"] == 3, "the plan's rows, not the API's arithmetic"
