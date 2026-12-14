"""A preview writes nothing (ADR-0043; TASK-DK0103, TASK-DK0264).

The other half of the preview's contract, and a separate job from the page it draws: this
module owns one claim — **the preview persists no row** — and the counts that prove it. The
counts are scoped to the acting user's own rows, so another suite composing on the shared test
database cannot move them.
"""

from __future__ import annotations

import uuid

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.composition.errors import EditionPageLimitError
from tests.preview_fixtures import LAYOUT, NOW, auth_cookie, curated_paper, paper
from tests.preview_fixtures import client as client
from tests.support import make_user

pytestmark = pytest.mark.slow


async def _counts(session: AsyncSession, user_id: uuid.UUID) -> dict[str, int]:
    """Rows **this test's user** owns in every table a compose writes, so "writes nothing"
    is one compare.

    Scoped to the user, because a table's total is not this test's evidence: another suite
    composing on the shared test database moves it, and the compare then fails about the
    other test's rows (`editions: 62018 != 62010`). Rules are repo-scoped anyway, so a row
    this act wrote for this user is the whole claim; a row for another user was not ours to
    count.
    """
    statements = {
        "editions": "SELECT count(*) FROM editions WHERE user_id = :u",
        "edition_items": "SELECT count(*) FROM edition_items WHERE user_id = :u",
        "edition_cuts": "SELECT count(*) FROM edition_cuts WHERE user_id = :u",
        "profile_item_seen": "SELECT count(*) FROM profile_item_seen WHERE user_id = :u",
        # A curated compose writes one plan row per frame (ADR-0089 §3), so a curated
        # preview that ran a compose would be counted here.
        "edition_page_plans": "SELECT count(*) FROM edition_page_plans WHERE user_id = :u",
    }
    return {
        table: int(await session.scalar(text(statement), {"u": user_id}) or 0)
        for table, statement in statements.items()
    }


async def test_preview_page_limit_is_a_specific_problem_and_writes_nothing(
    client: httpx.AsyncClient, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Asserts about the acting user's own rows, so another suite's compose cannot move it."""
    user = await make_user(session)
    profile = await paper(session, user)
    await auth_cookie(client, session, user)
    before = await _counts(session, user)

    async def fail(*args: object, **kwargs: object) -> None:
        raise EditionPageLimitError()

    monkeypatch.setattr("app.services.compose.ComposeService.plan", fail)
    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "edition_page_limit"
    assert "page limit" in response.json()["detail"]
    assert await _counts(session, user) == before


async def test_a_preview_writes_nothing(client: httpx.AsyncClient, session: AsyncSession) -> None:
    """Asserts about the acting user's own rows, so another suite's compose cannot move it."""
    user = await make_user(session)
    profile = await paper(session, user, layout=LAYOUT)
    await auth_cookie(client, session, user)
    before = await _counts(session, user)

    response = await client.post(
        f"/v1/profiles/{profile}/editions/preview", json={"layout": LAYOUT}
    )
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["number"] == 0
    assert await _counts(session, user) == before

    # And the paper's next edition still takes number 1: a preview spends none.
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile, now=NOW, trigger="manual")
    await session.commit()
    number = await session.scalar(
        text("SELECT number FROM editions WHERE id = :id"), {"id": edition_id}
    )
    assert number == 1


async def test_a_curated_preview_writes_nothing(
    client: httpx.AsyncClient, session: AsyncSession
) -> None:
    """The curated engine's run is reads-only, and the counts say so rather than the claim."""
    user = await make_user(session)
    profile = await curated_paper(session, user)
    await auth_cookie(client, session, user)
    before = await _counts(session, user)

    response = await client.post(f"/v1/profiles/{profile}/editions/preview", json={})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["number"] == 0
    assert await _counts(session, user) == before
