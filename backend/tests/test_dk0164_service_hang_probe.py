"""A repeated page is now a cut, so the service composes instead of hanging.

Before the progress guard (ADR-0052), these two inputs asked for a new page,
got the same state back, and asked forever: the compose job never returned. The
guard records a truthful reason and the edition prints.
"""

from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.walk import REASON_OPENING
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper


async def _cut_codes(session: AsyncSession, edition: object, user: object) -> list[str]:
    rows = (
        (
            await session.execute(
                text("SELECT reasons FROM edition_cuts WHERE edition_id=:e AND user_id=:u"),
                {"e": edition, "u": user},
            )
        )
        .scalars()
        .all()
    )
    return [reason.get("code") for row in rows for reason in row]


async def _cut_reasons(session: AsyncSession, edition: object, user: object) -> list[str]:
    rows = (
        (
            await session.execute(
                text("SELECT reasons FROM edition_cuts WHERE edition_id=:e AND user_id=:u"),
                {"e": edition, "u": user},
            )
        )
        .scalars()
        .all()
    )
    return [reason.get("params", {}).get("reason") for row in rows for reason in row]


async def test_a_later_section_that_cannot_open_a_page_is_cut_not_looped(
    session: AsyncSession,
) -> None:
    user = await make_user(session)
    layout = {
        "schema": 1,
        "name": "Opening probe",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["beta"]}},
            {"key": "later", "title": "Later", "feed": {"aliases": ["alpha"]}},
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    rows_in: tuple[tuple[str, str, dict[str, object]], ...] = (
        ("beta", "Small", {}),
        ("alpha", "Big", {"body": [{"kind": "paragraph", "text": "harbour " * 280}]}),
    )
    for alias, title, payload in rows_in:
        await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=title,
            title=title,
            url=f"https://example.com/{title}",
            published_at=NOW - timedelta(minutes=1),
            payload=payload,
        )

    edition = await _compose(session, profile)

    printed = (
        (
            await session.execute(
                text("SELECT section_key FROM edition_items WHERE edition_id=:e AND user_id=:u"),
                {"e": edition, "u": user},
            )
        )
        .scalars()
        .all()
    )
    assert printed == ["front"]
    assert REASON_OPENING in await _cut_reasons(session, edition, user)
    # The story did not print, so it must stay unseen for a later edition.
    seen = await session.scalar(
        text("SELECT count(*) FROM profile_item_seen WHERE profile_id=:p AND user_id=:u"),
        {"p": profile, "u": user},
    )
    assert seen == 1  # the front page's own story only


async def test_an_oversized_video_grid_is_cut_not_looped(session: AsyncSession) -> None:
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Video progress probe",
        "sections": [
            {
                "key": "watch",
                "title": "Watch",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "videos", "selection": {"media": "video"}}],
            }
        ],
    }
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
        payload={"channel": "description " * 2000},
    )

    edition = await _compose(session, profile)

    # One caption is taller than a page, so the grid cannot print at all: the
    # size is the reason, and the walk says so instead of looping.
    assert await _cut_codes(session, edition, user) == ["cut_unplaceable"]
