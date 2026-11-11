"""A pin the paper cannot honour writes no edition (TASK-DK0333).

This is the **acceptance test at the real compose entry point**: a reader's must-print pin names a
story too long to print whole, and `ComposeService.compose` — the call the scheduler and the API
both make — must refuse rather than answer with the legacy paper that lacks the story. It reads a
database, so it lives here, marked slow, and not inside `test_compose_service.py`: that file is at
its line budget, and a new file is the honest way to add a test rather than a raised ceiling.

The engine-failure direction (rung 2's fallback, unchanged) is proved without a database in
`test_compose_intent.py::test_an_engine_failure_still_falls_back_and_records_why`.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


async def _paper(
    session: AsyncSession, *, user_id: uuid.UUID
) -> tuple[uuid.UUID, dict[str, uuid.UUID]]:
    """A profile plus one source it reads, aliased `alpha`."""
    profile = await seed_profile(session, user_id=user_id)
    source_id = await seed_source(session, user_id=user_id, alias="alpha", tags=())
    await link_source(
        session, user_id=user_id, profile_id=profile, source_id=source_id, alias="alpha"
    )
    return profile, {"alpha": source_id}


async def _rows(session: AsyncSession, query: str, **params: object) -> list[dict]:
    result = await session.execute(text(query), params)
    return [dict(r) for r in result.mappings().all()]

async def test_a_pin_the_paper_cannot_honour_writes_no_edition(session: AsyncSession) -> None:
    """The acceptance test at the real compose entry point, through `ComposeService.compose`.

    A must-print pin names a story too long to print whole. The intent engine refuses, and the
    reader gets **no edition at all** — not the legacy paper with the story missing and the reason
    stored behind the scenes. The refusal names the story by its title, which is the one thing that
    makes it actionable.
    """
    from app.services.compose import ComposeService
    from app.services.pin_refusals import PinUnsatisfied

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user)
    _, version = await seed_item(
        session,
        user_id=user,
        source_id=sources["alpha"],
        external_id="huge",
        title="The story the reader pinned",
        url="https://example.invalid/huge",
        published_at=NOW,
        payload={
            "body": [
                {"kind": "paragraph", "text": f"Block {n} of the pinned story, long enough to be a "
                                              "real paragraph of prose on the page."}
                for n in range(400)
            ]
        },
    )
    layout = {
        "schema": 3,
        "name": "test",
        "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
        "pin": {"must_print": [str(version)], "at": "edition-1"},
    }
    await session.execute(
        text(
            "UPDATE profiles SET composer = 'intent', layout = CAST(:l AS jsonb)"
            " WHERE id = :p"
        ),
        {"l": json.dumps(layout), "p": profile},
    )

    with pytest.raises(PinUnsatisfied) as refused:
        await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.rollback()

    assert refused.value.story["title"] == "The story the reader pinned"
    assert refused.value.pin["what"] == "must-print"
    assert "The story the reader pinned" in str(refused.value)
    editions = await _rows(
        session, "SELECT 1 FROM editions WHERE profile_id = :p", p=profile
    )
    assert editions == [], "an unsatisfied pin writes nothing, not even the legacy paper"


# --- Ruling 2: the pin is spent by the write, and lives for one edition (DK0334) ----


async def _two_stories(session: AsyncSession, *, user_id: uuid.UUID, alias_id: uuid.UUID) -> dict:
    """Two ordinary stories, and the pin's view of them: the item id, not the version id.

    `third` is short on purpose. A pin resolves against the sequence's items (`TASK-DK0347`), and
    the sequence plans one content page per sheet — a briefs page takes the two short stories, so
    this day places all three and the pinned story is one the edition carries.
    """
    found = {}
    for name, blocks in (("pinned", 5), ("other", 9), ("third", 4)):
        item_id, version = await seed_item(
            session,
            user_id=user_id,
            source_id=alias_id,
            external_id=name,
            title=f"Story {name}",
            url=f"https://example.invalid/{name}",
            published_at=NOW,
            payload={"body": [{"kind": "paragraph", "text": f"Block {n} of {name}, long enough to "
                                                            "be a real paragraph of prose."}
                               for n in range(blocks)]},
        )
        found[name] = {"item_id": str(item_id), "version": str(version)}
    return found


async def _pin_into_layout(
    session: AsyncSession, profile: uuid.UUID, *, pin: dict, composer: str = "intent"
) -> None:
    """Write the setting straight into the row: today that is the only write path for a pin."""
    layout = {
        "schema": 3,
        "name": "test",
        "sections": [{"key": "latest", "title": "Latest", "span": 12, "window": "24h"}],
        "pin": pin,
    }
    await session.execute(
        text(
            "UPDATE profiles SET composer = :c, layout = CAST(:l AS jsonb) WHERE id = :p"
        ),
        {"c": composer, "l": json.dumps(layout), "p": profile},
    )
    await session.commit()  # the setting is the reader's, written before the attempt


async def _has_pin(session: AsyncSession, profile: uuid.UUID) -> bool:
    rows = await _rows(session, "SELECT layout ? 'pin' AS there FROM profiles WHERE id = :p",
                       p=profile)
    return bool(rows and rows[0]["there"])


async def test_a_successful_write_spends_the_pin_and_tomorrow_has_none(
    session: AsyncSession,
) -> None:
    """Falsifier 1: today the pin leads; the write spends it; the next edition is the material's.

    The consume is in the same transaction as the edition's insert, so this test would still pass
    if the process died after the commit -- and would fail if the consume were a second
    transaction, because a crash between them is exactly what the test cannot simulate here.
    """
    from app.services.compose import ComposeService

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user)
    stories = await _two_stories(session, user_id=user, alias_id=sources["alpha"])
    service = ComposeService(session)
    await _pin_into_layout(
        session, profile, pin={"lead": stories["pinned"]["item_id"], "at": "hand-written"}
    )

    first = await service.compose(profile, now=NOW, trigger="manual")
    await session.commit()
    plan = (await _rows(session, "SELECT composer_plan FROM editions WHERE id = :e",
                        e=first))[0]["composer_plan"]
    assert plan["lead"]["reason"]["code"] == "pinned-by-owner"
    assert plan["lead"]["reason"]["params"]["at"].startswith("1@"), "the attempt, not the setting"
    assert not await _has_pin(session, profile), "the successful write spent it"

    await seed_item(
        session, user_id=user, source_id=sources["alpha"], external_id="tomorrow",
        title="Tomorrow's story", url="https://example.invalid/tomorrow",
        published_at=NOW + timedelta(days=1),
        payload={"body": [{"kind": "paragraph", "text": f"Block {n} of tomorrow."}
                          for n in range(6)]},
    )
    await session.commit()
    second = await service.compose(profile, now=NOW + timedelta(days=1), trigger="manual")
    await session.commit()
    tomorrow = (await _rows(session, "SELECT composer_plan FROM editions WHERE id = :e",
                            e=second))[0]["composer_plan"]
    assert tomorrow["lead"]["reason"]["code"] != "pinned-by-owner", (
        "one pin, one edition: tomorrow the material leads"
    )


async def test_a_failed_attempt_keeps_the_pin(session: AsyncSession) -> None:
    """Falsifier 2: a failure is not a change of mind. The pin is still there after a refusal."""
    from app.services.compose import ComposeService
    from app.services.compose_intent import PinUnsatisfied

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user)
    _, huge = await seed_item(
        session, user_id=user, source_id=sources["alpha"], external_id="huge",
        title="The story that cannot print", url="https://example.invalid/huge",
        published_at=NOW,
        payload={"body": [{"kind": "paragraph", "text": f"Block {n} of the story."}
                          for n in range(400)]},
    )
    await _pin_into_layout(session, profile, pin={"must_print": [str(huge)]})

    with pytest.raises(PinUnsatisfied):
        await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.rollback()

    assert await _has_pin(session, profile), "the refusal did not spend the reader's request"


async def test_two_attempts_one_pin_the_loser_refuses_by_name(session: AsyncSession) -> None:
    """Falsifier 4: both attempts plan the pin; the second to write refuses naming its attempt."""
    from app.services.compose import ComposeService
    from app.services.pin_refusals import PinSpent

    user = await make_user(session)
    profile, sources = await _paper(session, user_id=user)
    stories = await _two_stories(session, user_id=user, alias_id=sources["alpha"])
    service = ComposeService(session)
    await _pin_into_layout(session, profile, pin={"lead": stories["pinned"]["item_id"]})

    first = await service.decide(profile, now=NOW, trigger="manual")
    second = await service.decide(profile, now=NOW, trigger="manual")
    await service.persist(first)
    assert await _has_pin(session, profile) is False

    with pytest.raises(PinSpent) as refused:
        await service.persist(second)
    assert refused.value.attempt == second.pin["at"]
    assert "already spent" in str(refused.value)
