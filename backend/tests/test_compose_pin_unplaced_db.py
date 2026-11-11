"""A pin resolves against the sequence's items, at the real compose entry point (`TASK-DK0347`).

The pin names a story the day placed **nowhere** — six thin stories, one on the front, three to a
briefs sheet, so two have no sheet of their own. Before this fix the paginator printed the whole
material and the pin found its story there, inside a paper the sequence had not planned. The fix
has two halves and this file proves the second at the consumer: the story never prints, and the
reader gets **no edition at all** rather than a paper that quietly lacks what they pinned.

The engine-failure direction (rung 2's fallback, unchanged) is
`test_compose_intent.py::test_an_engine_failure_still_falls_back_and_records_why`; the fitting half
of the pin is `test_compose_pin_db.py`.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


async def _unplaced_day(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]:
    """A paper, the four stories its sequence places, and the two it leaves out.

    Page one is the front and takes one story; the second sheet is a briefs page and takes three;
    the close is the third. Six thin stories therefore leave two with no sheet. Titles decide the
    day's reading order (`plan_material.material` sorts by clock, then title), so the alphabetically
    last story is one of the two placed nowhere.
    """
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha", tags=())
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    found: dict[str, tuple[uuid.UUID, uuid.UUID]] = {}
    for title in ("Alpha story", "Bravo story", "Charlie story", "Delta story",
                  "Echo story", "Zulu story"):
        found[title] = await seed_item(
            session,
            user_id=user_id,
            source_id=source_id,
            external_id=title.lower().replace(" ", "-"),
            title=title,
            url=f"https://example.invalid/{title.lower().replace(' ', '-')}",
            published_at=NOW,
            payload={
                "body": [
                    {"kind": "paragraph", "text": f"Block {n} of {title}, long enough to be a "
                                                  "paragraph of real prose on the page."}
                    for n in range(3)
                ]
            },
        )
    return profile, *found["Alpha story"], *found["Zulu story"]


async def test_a_pin_naming_a_story_the_day_placed_nowhere_writes_no_edition(
    session: AsyncSession,
) -> None:
    """Falsifier 2 at the consumer: both names, and `editions` stays empty."""
    from app.services.compose import ComposeService
    from app.services.pin_refusals import PinUnsatisfied

    user = await make_user(session)
    profile, _short_item, short_version, long_item, long_version = await _unplaced_day(
        session, user_id=user
    )
    layout = {
        "schema": 3,
        "name": "test",
        "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
        "pin": {"lead": str(long_item), "at": "hand-written"},
    }
    await session.execute(
        text("UPDATE profiles SET composer = 'intent', layout = CAST(:l AS jsonb) WHERE id = :p"),
        {"l": json.dumps(layout), "p": profile},
    )
    await session.commit()

    with pytest.raises(PinUnsatisfied) as refused:
        await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.rollback()

    assert refused.value.story["title"] == "Zulu story", "the story, by the name a reader knows"
    # A pin names the ITEM and resolves to the version the pool holds (`TASK-DK0334`), so the
    # refusal states the version; the pin's own name is the reader's, and `story` carries it.
    assert refused.value.pin == {
        "what": "lead",
        "value": str(long_version),
        "at": refused.value.pin["at"],
    }, "the pin names itself"
    assert str(short_version) in refused.value.offered["placed"], (
        "and what the edition could print: the stories the sequence placed"
    )
    assert len(refused.value.offered["placed"]) == 4, "four of the six stories have a sheet"
    editions = await session.execute(
        text("SELECT 1 FROM editions WHERE profile_id = :p"), {"p": profile}
    )
    assert editions.all() == [], "an unplaced pin writes nothing, not even the legacy paper"
