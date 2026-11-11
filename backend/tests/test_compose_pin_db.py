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
from datetime import UTC, datetime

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
    from app.services.compose_intent import PinUnsatisfied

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
