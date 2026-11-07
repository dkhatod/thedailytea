"""Safely characterize a service-reachable section-opening progress defect."""

from datetime import timedelta
from inspect import currentframe
from types import FrameType

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.sheet import Paper
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

pytestmark = pytest.mark.slow


async def test_later_section_can_repeat_the_same_empty_page(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    class RepeatedPage(Exception):
        pass

    original = Paper.new_page
    previous: Paper | None = None
    previous_frame: FrameType | None = None

    def guard(paper: Paper) -> Paper | None:
        nonlocal previous, previous_frame
        frame = currentframe()
        caller = frame.f_back if frame is not None else None
        if caller is previous_frame and paper == previous:
            assert caller is not None and caller.f_code.co_name == "_place_story"
            raise RepeatedPage
        previous, previous_frame = paper, caller
        return original(paper)

    monkeypatch.setattr(Paper, "new_page", guard)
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
        (
            "alpha",
            "Big",
            {"body": [{"kind": "paragraph", "text": "harbour " * 280}]},
        ),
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

    with pytest.raises(RepeatedPage):
        await _compose(session, profile)

    editions = await session.scalar(
        text("SELECT count(*) FROM editions WHERE profile_id = :p AND user_id = :u"),
        {"p": profile, "u": user},
    )
    seen = await session.scalar(
        text("SELECT count(*) FROM profile_item_seen WHERE profile_id = :p AND user_id = :u"),
        {"p": profile, "u": user},
    )
    assert editions == seen == 0


@pytest.mark.parametrize(
    "payload",
    [
        {"channel": "description " * 2000},
        {"image": {"url": "https://example.com/tall", "width": 1, "height": 10}},
    ],
)
async def test_oversized_video_can_repeat_a_page_in_the_service(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch, payload: dict[str, object]
) -> None:
    class RepeatedPage(Exception):
        pass

    original = Paper.new_page
    previous: Paper | None = None
    previous_frame: FrameType | None = None

    def guard(paper: Paper) -> Paper | None:
        nonlocal previous, previous_frame
        frame = currentframe()
        caller = frame.f_back if frame is not None else None
        if caller is previous_frame and paper == previous:
            assert caller is not None and caller.f_code.co_name == "_place_tile"
            raise RepeatedPage
        previous, previous_frame = paper, caller
        return original(paper)

    monkeypatch.setattr(Paper, "new_page", guard)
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
        payload=payload,
    )
    with pytest.raises(RepeatedPage):
        await _compose(session, profile)
    editions = await session.scalar(
        text("SELECT count(*) FROM editions WHERE profile_id = :p AND user_id = :u"),
        {"p": profile, "u": user},
    )
    seen = await session.scalar(
        text("SELECT count(*) FROM profile_item_seen WHERE profile_id = :p AND user_id = :u"),
        {"p": profile, "u": user},
    )
    assert editions == seen == 0
