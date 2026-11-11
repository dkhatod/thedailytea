"""A look that could not hold an item does not bind a block that can.

ADR-0052: `cut_unplaceable` means *no page could hold that block*, which is a
fact about the block and its look, not about the paper. A tile panel prints no
body text, so it holds a video whose indivisible paragraph no story block could.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.arrange import Block, BlockItem
from app.composition.layout import PageGeometry, Section, place
from app.composition.typography import TypeSpec
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper
from tests.test_dk0164_hand_back_service import _cuts, _printed


def test_an_unplaceable_cut_records_the_look_it_could_not_print_in() -> None:
    """The reason is section- and look-scoped, not a global verdict."""
    front = BlockItem(item_version_id=uuid.uuid4(), text="Short.", title="Front")
    huge = BlockItem(item_version_id=uuid.uuid4(), text="", title="Very long title " * 4000)
    plan = place(
        sections=[
            Section("front", (Block("lead", (front,)),), pages=None),
            Section("listen", (Block("rows", (huge,), look="row"),), pages=None),
        ],
        geometry=PageGeometry(),
        type_spec=TypeSpec(),
        spans=[[12], [4]],
        masthead=False,
    )

    assert plan.cuts[0].code == "cut_unplaceable"
    assert plan.cuts[0].params["look"] == "row"


async def test_a_video_no_story_block_can_hold_prints_as_a_tile(
    session: AsyncSession,
) -> None:
    """One paragraph is taller than a page; a tile prints no body text at all."""
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Unplaceable hand-back",
        "sections": [
            {
                "key": "front",
                "title": "Front",
                "feed": {"aliases": ["beta"]},
                "pages": 1,
                "blocks": [{"key": "lead", "look": "story"}],
            },
            {
                "key": "inside",
                "title": "Inside",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "body", "look": "story"}],
            },
            {
                "key": "watch",
                "title": "Watch",
                "feed": {"aliases": ["alpha"]},
                "blocks": [{"key": "grid", "selection": {"media": "video"}}],
            },
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="small",
        title="Small",
        url="https://example.com/small",
        published_at=NOW - timedelta(minutes=2),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="giant",
        title="Giant video",
        url="https://example.com/giant",
        published_at=NOW - timedelta(minutes=1),
        item_type="video",
        # One indivisible paragraph taller than a page: no story block can hold
        # it, and a tile does not print body text at all.
        payload={"body": [{"kind": "paragraph", "text": "harbour " * 2000}]},
    )

    edition = await _compose(session, profile)
    printed = await _printed(session, edition)
    cuts = await _cuts(session, edition)

    assert ("watch", "Giant video") in printed, (printed, cuts)
