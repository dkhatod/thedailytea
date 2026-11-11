"""The hand-back's edges: who wins, which overflow, and what identity means.

The contract is in ADR-0052 and the guards are in `test_hand_back_limits.py`.
These tests cover the corners where a recovery interacts with an older rule, and
each one names the rule it protects:

1. **The earlier section wins.** A story placed where it was first selected stays
   there; a later section that also matched it is cut `cut_claimed_by_section`.
   Recovery moves a *shed* story, never a printed one.
2. **Overflow is the reader's setting, not the composer's.** A hand-back must
   behave the same under `overflow: cut` and `overflow: continue`.
3. **Identity is the canonical URL, and a missing one is not a match.** Two
   `status_event` items have no URL; they are two stories, not one twice. A
   null-URL item can still be recovered.
4. **A `repeat` section is a valid receiver.** It asks to print its items again,
   not to reprint somebody else's story twice.
5. **The preview shows the same recovery and writes nothing.** It calls `plan()`,
   the compose calls `plan()` then `persist()`, so the reader cannot be shown a
   paper the scheduler would not print.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.compose import ComposeService
from tests.compose_fixtures import seed_item
from tests.support import make_user
from tests.test_compose_service import NOW, _paper

BIG = "harbour " * 250
FITS = "harbour " * 40


def _facets(row: dict[str, object]) -> object:
    """The typed view a row's `display` carries, or None when it has none."""
    display = row.get("display")
    return display.get("facets") if isinstance(display, dict) else None


async def _printed(session: AsyncSession, edition: uuid.UUID) -> list[tuple[str, str]]:
    rows = (
        await session.execute(
            text(
                "SELECT section_key, display FROM edition_items"
                " WHERE edition_id = :id ORDER BY page, row"
            ),
            {"id": edition},
        )
    ).mappings()
    return [(row["section_key"], row["display"]["facets"]["title"]) for row in rows]


async def _cuts(session: AsyncSession, edition: uuid.UUID) -> list[tuple[str, str]]:
    rows = (
        await session.execute(
            text("SELECT section_key, reasons FROM edition_cuts WHERE edition_id = :id"),
            {"id": edition},
        )
    ).mappings()
    return [(row["section_key"], reason["code"]) for row in rows for reason in row["reasons"]]


async def _rows_for(session: AsyncSession, profile: uuid.UUID, table: str) -> int:
    """Rows one profile owns in `table`, scoped the way the schema scopes it.

    A preview is "writes nothing", and the test database is shared with the story
    of other tests, so the count must be the profile's own.
    """
    column = "edition_id" if table == "edition_cuts" else "profile_id"
    if column == "edition_id":
        query = (
            f"SELECT count(*) FROM {table} c"  # noqa: S608 - fixed table names
            " JOIN editions e ON e.id = c.edition_id WHERE e.profile_id = :p"
        )
    else:
        query = f"SELECT count(*) FROM {table} WHERE {column} = :p"  # noqa: S608
    return int(await session.scalar(text(query), {"p": profile}))


def _two_sections(overflow: str | None = None, repeat: bool = False) -> dict:
    """A front page too small for the tall story, and a later section that can."""
    later: dict = {"key": "later", "title": "Later", "feed": {"aliases": ["alpha"]}}
    if repeat:
        later["repeat"] = True
    layout: dict = {
        "schema": 1,
        "name": "Edges",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha", "beta"]}, "pages": 1},
            later,
        ],
    }
    if overflow is not None:
        layout["overflow"] = overflow
    return layout


async def _seed_tall_and_short(
    session: AsyncSession, *, overflow: str | None = None, repeat: bool = False
) -> tuple[uuid.UUID, dict]:
    user = await make_user(session)
    profile, sources = await _paper(
        session,
        user_id=user,
        aliases=["alpha", "beta"],
        layout=_two_sections(overflow, repeat),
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
    return profile, sources


# --- 1. the earlier section wins -------------------------------------------


async def test_the_section_that_placed_the_story_keeps_it(session: AsyncSession) -> None:
    """A printed story is not re-offered: `claimed_by_section` is not a shed cut.

    Recovery exists for a story no page could hold where it was claimed. A story
    that did print is a decision: the later section that also matched it is cut,
    and the paper carries one copy.
    """
    user = await make_user(session)
    layout = {
        "schema": 1,
        "name": "Reverse",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha"]}, "pages": 1},
            {"key": "later", "title": "Later", "feed": {"aliases": ["alpha"]}},
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"], layout=layout)
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="Big",
        title="Big",
        url="https://example.com/big",
        published_at=NOW - timedelta(minutes=5),
        payload={"body": [{"kind": "paragraph", "text": FITS}]},
    )

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert await _printed(session, edition) == [("front", "Big")]
    assert ("later", "cut_claimed_by_section") in await _cuts(session, edition)


# --- 2. both overflow policies ---------------------------------------------


@pytest.mark.parametrize("overflow", ["cut", "continue"])
async def test_both_overflow_policies_recover_the_shed_story(
    session: AsyncSession, overflow: str
) -> None:
    """`overflow` decides what a section does past its allowance, not whether a
    story the front page could not start is recovered.

    Under `cut` the extra items are cut where they were claimed; under
    `continue` they print at the back of the paper. The front page's tall story
    is a different case: it never started, so the later section takes it either
    way, exactly once.
    """
    profile, _sources = await _seed_tall_and_short(session, overflow=overflow)

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    printed = await _printed(session, edition)
    assert printed == [("front", "Small"), ("later", "Big")]


# --- 3. identity: a null canonical URL -------------------------------------


async def test_two_null_url_items_are_two_stories(session: AsyncSession) -> None:
    """`status_event` items carry no URL, so they must not dedupe each other.

    The duplicate rule is a canonical-URL rule. With no URL there is nothing to
    match, and treating `None` as a value would silently drop every second status
    line in a paper.
    """
    user = await make_user(session)
    layout = {
        "schema": 1,
        "name": "Status",
        "sections": [
            {"key": "front", "title": "Front", "feed": {"aliases": ["alpha"]}},
            {"key": "later", "title": "Later", "feed": {"aliases": ["alpha"]}},
        ],
    }
    profile, sources = await _paper(session, user_id=user, aliases=["alpha"], layout=layout)
    for index, title in enumerate(("Status one", "Status two")):
        await seed_item(
            session,
            user_id=user,
            source_id=sources["alpha"],
            external_id=title,
            title=title,
            url=None,
            item_type="status_event",
            published_at=NOW - timedelta(minutes=5 + index),
        )

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    printed = [title for _section, title in await _printed(session, edition)]
    assert sorted(printed) == ["Status one", "Status two"]
    assert all(code != "duplicate_of" for _section, code in await _cuts(session, edition))


async def test_a_null_url_item_can_be_recovered(session: AsyncSession) -> None:
    """Recovery keys on the item version, so a story without a URL still moves."""
    user = await make_user(session)
    profile, sources = await _paper(
        session, user_id=user, aliases=["alpha", "beta"], layout=_two_sections()
    )
    await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="Status one",
        title="Status one",
        url=None,
        item_type="status_event",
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

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    assert await _printed(session, edition) == [
        ("front", "Small"),
        ("later", "Status one"),
    ]


# --- 4. a repeat section as the receiver -----------------------------------


async def test_a_repeat_section_can_receive_a_hand_back(session: AsyncSession) -> None:
    """`repeat: true` asks to print its own items again, not to print this one twice.

    The section skips the seen and duplicate checks, which is what a "parcels
    arriving today" section is for. It is still one paper: the recovered story
    appears once.
    """
    profile, _sources = await _seed_tall_and_short(session, repeat=True)

    edition = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()

    printed = await _printed(session, edition)
    assert printed == [("front", "Small"), ("later", "Big")]
    assert sum(1 for _section, title in printed if title == "Big") == 1


# --- 5. the preview --------------------------------------------------------


async def test_the_preview_shows_the_recovery_and_writes_nothing(
    session: AsyncSession,
) -> None:
    """What the reader is shown is what the scheduler would print, minus the writes."""
    profile, _sources = await _seed_tall_and_short(session)

    composed = await ComposeService(session).plan(profile, now=NOW, trigger="preview")

    titles = []
    for row in composed.item_rows:
        facets = _facets(row)
        if isinstance(facets, dict):
            titles.append(facets["title"])
    assert titles == ["Small", "Big"]
    # Nothing is written: no edition, no cut, no seen row.
    assert await _rows_for(session, profile, "editions") == 0
    assert await _rows_for(session, profile, "edition_cuts") == 0
    assert await _rows_for(session, profile, "profile_item_seen") == 0
