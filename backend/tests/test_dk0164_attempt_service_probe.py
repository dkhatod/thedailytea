"""A story that printed in full is not left out, even if a teaser failed (ADR-0052)."""

from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

import app.composition.walk as walk
from app.composition.arrange import blocks_of
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow


async def test_failed_teaser_row_and_successful_full_line_for_same_video(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Attempt scope probe",
        "sections": [
            {
                "key": "tease",
                "title": "Tease",
                "feed": {"aliases": ["alpha", "beta"]},
                "blocks": [
                    {"key": "lead", "selection": {"feed": {"aliases": ["beta"]}}},
                    {
                        "key": "row",
                        "style": "brief",
                        "look": "row",
                        "selection": {"feed": {"aliases": ["alpha"]}, "media": "video"},
                    },
                ],
            },
            {
                "key": "full",
                "title": "Full",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "line", "look": "line", "selection": {"media": "video"}}],
            },
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="lead",
        title="Lead",
        url="https://example.com/lead",
        published_at=NOW - timedelta(minutes=1),
    )
    item, _ = await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="video",
        title="Video",
        url="https://example.com/video",
        published_at=NOW - timedelta(minutes=1),
        item_type="video",
        payload={"channel": "description " * 2000},
    )
    edition = await _compose(session, profile)
    rows = (
        (
            await session.execute(
                text("SELECT section_key FROM edition_items WHERE edition_id=:e AND user_id=:u"),
                {"e": edition, "u": user},
            )
        )
        .scalars()
        .all()
    )
    cuts = (
        (
            await session.execute(
                text(
                    "SELECT section_key, reasons FROM edition_cuts "
                    "WHERE edition_id=:e AND user_id=:u"
                ),
                {"e": edition, "u": user},
            )
        )
        .mappings()
        .all()
    )
    seen = await session.scalar(
        text(
            "SELECT count(*) FROM profile_item_seen "
            "WHERE profile_id=:p AND user_id=:u AND item_id=:i"
        ),
        {"p": profile, "u": user, "i": item},
    )
    assert sorted(rows) == ["full", "tease"]
    # A story that printed in full is not on the Left out page (ADR-0052), and
    # it is seen once. Before the hand-back the paper listed it as left out and
    # left it unseen, which was the defect this probe recorded.
    assert cuts == []
    assert seen == 1


async def test_authored_block_height_is_not_passed_to_service_walk(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await make_user(session)
    section = {
        "key": "watch",
        "title": "Watch",
        "feed": {"aliases": ["alpha"]},
        "blocks": [{"key": "videos", "height": "quarter", "selection": {"media": "video"}}],
    }
    assert blocks_of(section, 3)[0].height == "quarter"
    layout = {"schema": 3, "name": "Height probe", "sections": [section]}
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="video",
        title="Video",
        url="https://example.com/video",
        published_at=NOW - timedelta(minutes=1),
        item_type="video",
    )
    observed: list[str | None] = []
    original = walk._walk_section

    def observe(current, candidate, pattern, *, opens_paper):
        observed.extend(block.height for block in candidate.blocks if block.key == "videos")
        return original(current, candidate, pattern, opens_paper=opens_paper)

    monkeypatch.setattr(walk, "_walk_section", observe)
    await _compose(session, profile)
    assert observed and set(observed) == {None}
