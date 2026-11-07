"""Service-level target: the paper recovers a story the front page shed.

Confirmed design (owner, 2026-11-07): a claim comes from selection, but only a
placement may keep it. After the solve, an item that its claimant did not print
for **space** is offered to the first later section whose feed matches it, and
that section prints it **after** its own stories. Two solves, no marker in the
reader's view, no transitive recovery.

The first test is the guard: the front page shedding the story is correct and must
survive. The second is the target and fails until the release exists.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _compose, _paper

BIG = "harbour " * 250


async def _owner(session: AsyncSession, edition: uuid.UUID) -> uuid.UUID:
    return uuid.UUID(
        str(
            await session.scalar(
                text("SELECT user_id FROM editions WHERE id = :id"), {"id": edition}
            )
        )
    )


async def _printed(session: AsyncSession, edition: uuid.UUID) -> list[tuple[str, str]]:
    rows = (
        await session.execute(
            text(
                "SELECT section_key, display FROM edition_items"
                " WHERE edition_id = :id AND user_id = :u ORDER BY section_key, row"
            ),
            {"id": edition, "u": await _owner(session, edition)},
        )
    ).mappings()
    return [(row["section_key"], row["display"]["facets"]["title"]) for row in rows]


async def _cuts(session: AsyncSession, edition: uuid.UUID) -> list[tuple[str, str, str | None]]:
    rows = (
        await session.execute(
            text(
                "SELECT section_key, reasons FROM edition_cuts"
                " WHERE edition_id = :id AND user_id = :u"
            ),
            {"id": edition, "u": await _owner(session, edition)},
        )
    ).mappings()
    return [
        (row["section_key"], reason["code"], reason.get("params", {}).get("reason"))
        for row in rows
        for reason in row["reasons"]
    ]


async def _composed(
    session: AsyncSession, *, later_aliases: list[str] | None = None
) -> tuple[list[tuple[str, str]], list, bool]:
    """The front page cannot print both stories; the later section has room."""
    user = await make_user(session)
    layout = {
        "schema": 1,
        "name": "Hand back",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha", "beta"]}, "pages": 1},
            {
                "key": "later",
                "title": "Later",
                "feed": {"aliases": later_aliases or ["alpha"]},
            },
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha", "beta"], layout=layout)
    big_id, _version = await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="Big",
        title="Big",
        url="https://example.com/big",
        published_at=NOW - timedelta(minutes=5),
        payload={"body": [{"kind": "paragraph", "text": BIG}]},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="Small",
        title="Small",
        url="https://example.com/small",
        published_at=NOW - timedelta(minutes=6),
    )
    edition = await _compose(session, profile)
    seen = {
        row["item_id"]
        for row in (
            await session.execute(
                text(
                    "SELECT item_id FROM profile_item_seen WHERE profile_id = :p AND user_id = :u"
                ),
                {"p": profile, "u": user},
            )
        ).mappings()
    }
    return (
        await _printed(session, edition),
        await _cuts(session, edition),
        big_id in seen,
    )


async def test_the_later_section_prints_what_the_front_page_gave_up(
    session: AsyncSession,
) -> None:
    """Rule 2 with room: one extra solve recovers the story, and no marker."""
    printed, cuts, seen = await _composed(session)

    assert printed == [("front", "Small"), ("later", "Big")]
    assert sum(1 for _section, title in printed if title == "Big") == 1
    # The reader is not told "claimed by Front" for a story that printed here,
    # and the shed record is gone because the story is in the paper.
    assert all(code != "claimed_by_section" for _section, code, _reason in cuts)
    assert ("front", "cut_moved_for_space", "front_page") not in cuts
    # A printed story becomes seen, exactly once.
    assert seen is True


async def test_a_section_that_cannot_reach_the_story_leaves_it_unseen(
    session: AsyncSession,
) -> None:
    """Rule 3: no recovery across an incompatible feed, and no false seen row."""
    printed, cuts, seen = await _composed(session, later_aliases=["beta"])

    assert printed == [("front", "Small")]
    assert ("front", "cut_moved_for_space", "front_page") in cuts
    assert seen is False


async def test_a_hand_back_cannot_exceed_a_blocks_own_cap(session: AsyncSession) -> None:
    """P2: an authored `max_items` is editorial capacity, not a page budget.

    The receiving block owns one item of its own (`Fresh`, from `gamma`), which
    fills the cap. The hand-back then offers the tall `alpha` story it never
    asked for. If that story prints here, the release bypassed the cap.
    """
    user = await make_user(session)
    layout = {
        "schema": 3,
        "name": "Cap probe",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha", "beta"]}, "pages": 1},
            {
                "key": "later",
                "title": "Later",
                "feed": {"aliases": ["alpha", "gamma"]},
                "blocks": [
                    {
                        "key": "one",
                        # The authored key is `max`, not `max_items`: a first
                        # version of this probe set the wrong key and proved
                        # nothing, because the block had no cap at all.
                        "max": 1,
                        "selection": {"feed": {"aliases": ["alpha", "gamma"]}},
                    }
                ],
            },
        ],
    }
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha", "beta", "gamma"], layout=layout
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="Big",
        title="Big",
        url="https://example.com/big",
        published_at=NOW - timedelta(minutes=5),
        payload={"body": [{"kind": "paragraph", "text": BIG}]},
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["beta"],
        external_id="Small",
        title="Small",
        url="https://example.com/small",
        published_at=NOW - timedelta(minutes=6),
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["gamma"],
        external_id="Fresh",
        title="Fresh",
        url="https://example.com/fresh",
        published_at=NOW - timedelta(minutes=1),
    )
    edition = await _compose(session, profile)
    printed = await _printed(session, edition)
    later = [title for section, title in printed if section == "later"]

    cuts = await _cuts(session, edition)
    assert later == ["Fresh"], f"the cap says one item, the paper printed {later}"
    # The refusal is truthful: the front page's own cut survives, because no
    # block that could hold the story had room it was allowed to use.
    assert ("front", "cut_moved_for_space", "front_page") in cuts
