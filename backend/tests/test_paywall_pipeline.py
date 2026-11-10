"""A body the paper cannot prove is whole never reaches an edition (ADR-0070).

This file proves the gate on the **pool**, at the surface a curating paper sees:

- the **pool**: a paid preview and an unproven post are not candidates, and the
  edition's frozen source snapshot says what was refused, per source;
The rule itself is `app.composition.paywall`, and its other two gates — the
measure step and the edition read — are pinned in `test_paywall.py`. These
cases are Postgres behaviour (`verify-full`), like `test_compose_service.py`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from tests.compose_fixtures import link_source, seed_item, seed_profile, seed_source
from tests.support import make_user

pytestmark = pytest.mark.slow

NOW = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)


def claim(state: str, body: str, audience: str | None = None) -> dict[str, object]:
    return {"state": state, "body": body, "audience": audience}


def payload(body_text: str, paywall: dict[str, object] | None) -> dict[str, object]:
    """An article payload, with or without a classification."""
    one: dict[str, object] = {
        "summary": f"Deck of {body_text}",
        "author": "A Writer",
        "body": [{"kind": "paragraph", "text": f"Body of {body_text}."}],
    }
    if paywall is not None:
        one["paywall"] = paywall
    return one


async def _paper(session: AsyncSession, user_id: uuid.UUID) -> tuple[uuid.UUID, uuid.UUID]:
    profile = await seed_profile(session, user_id=user_id)
    source = await seed_source(session, user_id=user_id, alias="alpha")
    await link_source(session, user_id=user_id, profile_id=profile, source_id=source, alias="alpha")
    return profile, source


async def _seed(
    session: AsyncSession,
    user_id: uuid.UUID,
    source_id: uuid.UUID,
    *,
    title: str,
    hours_old: int,
    paywall: dict[str, object] | None,
    external_id: str | None = None,
) -> None:
    await seed_item(
        session,
        user_id=user_id,
        source_id=source_id,
        external_id=external_id or f"item-{title.lower().replace(' ', '-')}",
        title=title,
        url=f"https://a.example/{uuid.uuid4().hex[:8]}",
        published_at=NOW - timedelta(hours=hours_old),
        payload=payload(title.lower(), paywall),
    )


async def _compose(session: AsyncSession, profile_id: uuid.UUID) -> uuid.UUID:
    from app.services.compose import ComposeService

    edition_id = await ComposeService(session).compose(profile_id, now=NOW, trigger="manual")
    await session.commit()
    return edition_id


async def _printed(session: AsyncSession, edition_id: uuid.UUID) -> list[str]:
    rows = await session.execute(
        text(
            "SELECT v.title FROM edition_items ei"
            " JOIN item_versions v ON v.id = ei.item_version_id"
            " WHERE ei.edition_id = :e ORDER BY ei.section_key, ei.position"
        ),
        {"e": edition_id},
    )
    return [row[0] for row in rows]


async def _snapshot(session: AsyncSession, edition_id: uuid.UUID) -> dict:
    row = await session.execute(
        text("SELECT frozen_sources FROM editions WHERE id = :e"), {"e": edition_id}
    )
    return row.scalar_one()["alpha"]


async def test_a_paid_preview_never_reaches_the_edition(session: AsyncSession) -> None:
    """The newest item is the preview, so a leak would take the lead slot."""
    user = await make_user(session)
    profile, source = await _paper(session, user)
    await _seed(
        session,
        user,
        source,
        title="Paid post",
        hours_old=1,
        paywall=claim("paid", "preview", "only_paid"),
    )
    await _seed(
        session, user, source, title="Free post", hours_old=2, paywall=claim("free", "full")
    )

    edition_id = await _compose(session, profile)

    assert await _printed(session, edition_id) == ["Free post"]
    assert (await _snapshot(session, edition_id))["paywall"] == {
        "printable": 1,
        "refused_paid": 1,
        "refused_unverified": 0,
    }


async def test_an_unproven_post_is_refused_and_the_edition_says_so(
    session: AsyncSession,
) -> None:
    """The archive said nothing, so the paper proves nothing — and records it."""
    user = await make_user(session)
    profile, source = await _paper(session, user)
    await _seed(
        session, user, source, title="Unproven", hours_old=1, paywall=claim("unverified", "unknown")
    )
    await _seed(
        session, user, source, title="Free post", hours_old=2, paywall=claim("free", "full")
    )

    edition_id = await _compose(session, profile)

    assert await _printed(session, edition_id) == ["Free post"]
    assert (await _snapshot(session, edition_id))["paywall"] == {
        "printable": 1,
        "refused_paid": 0,
        "refused_unverified": 1,
    }


async def test_a_present_but_unreadable_claim_is_refused(session: AsyncSession) -> None:
    """`{"paywall": null}` is a claim nobody can read, not an absence."""
    user = await make_user(session)
    profile, source = await _paper(session, user)
    await _seed(session, user, source, title="Null claim", hours_old=1, paywall=None)
    await session.execute(
        text(
            "UPDATE item_versions SET payload = payload || '{\"paywall\": null}'::jsonb"
            " WHERE user_id = :u AND title = 'Null claim'"
        ),
        {"u": user},
    )
    await _seed(
        session, user, source, title="Free post", hours_old=2, paywall=claim("free", "full")
    )

    edition_id = await _compose(session, profile)

    assert await _printed(session, edition_id) == ["Free post"]
    assert (await _snapshot(session, edition_id))["paywall"]["refused_unverified"] == 1


async def test_a_paid_post_the_reader_can_read_prints(session: AsyncSession) -> None:
    """A subscriber's copy is the whole post, so the paper prints it (ADR-0044)."""
    user = await make_user(session)
    profile, source = await _paper(session, user)
    await _seed(
        session,
        user,
        source,
        title="Subscribed post",
        hours_old=1,
        paywall=claim("paid", "full", "only_paid"),
    )

    edition_id = await _compose(session, profile)

    assert await _printed(session, edition_id) == ["Subscribed post"]
    assert (await _snapshot(session, edition_id))["paywall"]["refused_paid"] == 0


async def test_a_source_with_no_claim_keeps_its_snapshot_unchanged(
    session: AsyncSession,
) -> None:
    """An RSS source writes no claim, so nothing about its snapshot moves."""
    user = await make_user(session)
    profile, source = await _paper(session, user)
    await _seed(session, user, source, title="Ordinary", hours_old=1, paywall=None)

    edition_id = await _compose(session, profile)

    assert await _printed(session, edition_id) == ["Ordinary"]
    assert "paywall" not in await _snapshot(session, edition_id)
