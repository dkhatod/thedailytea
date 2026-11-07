"""The archive flag through the whole compose, not just the fill (ADR-0059).

`test_archive_fill.py` proves the policy in isolation. These tests prove the
wire: the block the reader flagged prints the old story, the reason it carries
says "archive" (not "within window"), and the edition's window count stops
claiming an item the paper printed.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow


def _layout(*, archive: bool, max_items: int = 2, window: str = "24h") -> dict:
    block: dict[str, object] = {"key": "rail", "max": max_items, "look": "line"}
    if archive:
        block["allow_archive"] = True
    return {
        "schema": 3,
        "name": "Archive probe",
        "sections": [
            {
                "key": "news",
                "title": "News",
                "window": window,
                "pages": 2,
                "feed": {"aliases": ["alpha"]},
                "blocks": [block],
            }
        ],
    }


async def _seed(
    session: AsyncSession, *, user: uuid.UUID, source: uuid.UUID, age_days: float, name: str
) -> uuid.UUID:
    _, version = await seed_item(
        session,
        user_id=user,
        source_id=source,
        external_id=name,
        title=name.title(),
        url=f"https://example.com/{name}",
        published_at=NOW - timedelta(days=age_days),
    )
    return version


async def _printed(
    session: AsyncSession, edition: uuid.UUID
) -> list[tuple[str, list[dict[str, object]]]]:
    rows = await session.execute(
        text(
            "SELECT v.title, i.reasons FROM edition_items i"
            " JOIN item_versions v ON v.id = i.item_version_id"
            " WHERE i.edition_id = :e ORDER BY v.title"
        ),
        {"e": edition},
    )
    return [
        (row["title"], [dict(reason) for reason in row["reasons"]]) for row in rows.mappings().all()
    ]


async def test_a_flagged_block_prints_an_old_unseen_story(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=_layout(archive=True, max_items=2)
    )
    await _seed(session, user=user, source=sources["alpha"], age_days=0.5, name="fresh")
    await _seed(session, user=user, source=sources["alpha"], age_days=9, name="old")

    edition = await _compose(session, profile)

    printed = await _printed(session, edition)
    assert [title for title, _ in printed] == ["Fresh", "Old"]
    old_reasons = printed[1][1]
    codes = [reason["code"] for reason in old_reasons]
    # The archive item says why it is here, and it does not claim to be inside
    # the window: the paper's honesty is the reason, not the placement.
    assert codes[:3] == ["matched_feed", "archive", "unseen"]
    assert "within_window" not in codes
    assert old_reasons[1]["params"] == {"window": "24h"}


async def test_the_flag_off_changes_nothing(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=_layout(archive=False, max_items=2)
    )
    await _seed(session, user=user, source=sources["alpha"], age_days=0.5, name="fresh")
    await _seed(session, user=user, source=sources["alpha"], age_days=9, name="old")

    edition = await _compose(session, profile)

    assert [title for title, _ in await _printed(session, edition)] == ["Fresh"]


async def test_a_printed_archive_item_leaves_the_window_count(session: AsyncSession) -> None:
    """The paper printed it, so the colophon must not say it fell outside."""
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=_layout(archive=True, max_items=2)
    )
    await _seed(session, user=user, source=sources["alpha"], age_days=0.5, name="fresh")
    await _seed(session, user=user, source=sources["alpha"], age_days=9, name="old")
    await _seed(session, user=user, source=sources["alpha"], age_days=10, name="older")

    edition = await _compose(session, profile)

    row = (
        (
            await session.execute(
                text("SELECT cut_window_count, cut_seen_count FROM editions WHERE id = :e"),
                {"e": edition},
            )
        )
        .mappings()
        .one()
    )
    # Two old items: one printed from the archive, one still outside the window.
    assert row["cut_window_count"] == 1


async def test_an_old_story_that_printed_before_is_not_filled(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=_layout(archive=True, max_items=2)
    )
    await _seed(session, user=user, source=sources["alpha"], age_days=0.5, name="first")
    old = await _seed(session, user=user, source=sources["alpha"], age_days=0.2, name="second")
    await _compose(session, profile)

    # The second edition: the old story has printed, and the archive may not
    # reprint it. Nothing in the window is left, so the paper is short.
    await session.execute(
        text("UPDATE item_versions SET published_at = :at WHERE id = :v"),
        {"at": NOW - timedelta(days=9), "v": old},
    )
    await session.commit()

    second = await _compose(session, profile, now=NOW + timedelta(days=1))

    assert [title for title, _ in await _printed(session, second)] == []


async def test_the_fill_stops_at_the_blocks_max(session: AsyncSession) -> None:
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha"], layout=_layout(archive=True, max_items=1)
    )
    for index in range(4):
        await _seed(
            session, user=user, source=sources["alpha"], age_days=9 + index, name=f"old{index}"
        )

    edition = await _compose(session, profile)

    assert len(await _printed(session, edition)) == 1
