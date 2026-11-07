"""Contents names a story a later section caught (ADR-0045 §3, ADR-0053).

The reservation makes the pointer rows a layout fact, so reading Contents again
after the hand-back cannot move a story. This test is that contract end to end.
"""

from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper
from tests.test_dk0164_hand_back_service import BIG


async def test_contents_points_to_a_recovered_story(session: AsyncSession) -> None:
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Recovery and Contents",
        "sections": [
            {
                "key": "front",
                "title": "Front",
                "feed": {"aliases": ["alpha", "beta"]},
                "pages": 1,
                "blocks": [
                    {"key": "stories"},
                    {"key": "inside", "look": "contents", "from": ["later"], "max": 5},
                ],
            },
            {
                "key": "later",
                "title": "Later",
                "feed": {"aliases": ["alpha", "gamma"]},
                "blocks": [{"key": "main"}],
            },
        ],
    }
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha", "beta", "gamma"], layout=layout
    )
    for alias, title, minutes, body in (
        ("alpha", "Big", 5, BIG),
        ("beta", "Small", 6, "short"),
        ("gamma", "Fresh", 1, "short"),
    ):
        await seed_item(
            session,
            user_id=user,
            source_id=sources[alias],
            external_id=title,
            title=title,
            url=f"https://example.com/{title.lower()}",
            published_at=NOW - timedelta(minutes=minutes),
            payload={"body": [{"kind": "paragraph", "text": body}]},
        )
    edition = await _compose(session, profile)
    rows = (
        (
            await session.execute(
                text(
                    "SELECT section_key, block_key, page, display FROM edition_items "
                    "WHERE edition_id = :edition AND user_id = :user"
                ),
                {"edition": edition, "user": user},
            )
        )
        .mappings()
        .all()
    )
    big = [
        r for r in rows if r["section_key"] == "later" and r["display"]["facets"]["title"] == "Big"
    ]
    pointers = [r for r in rows if r["block_key"] == "inside"]
    assert big, rows
    assert any(r["display"]["facets"]["title"] == "Fresh" for r in pointers), rows
    assert any(
        r["display"]["facets"]["title"] == "Big" and r["display"].get("pointer") == big[0]["page"]
        for r in pointers
    ), rows
