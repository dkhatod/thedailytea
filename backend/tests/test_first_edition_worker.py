"""First-edition job identity and refresh budget."""

import uuid

from app.worker import _job


def test_first_edition_payload_is_distinct_from_normal_manual_compose() -> None:
    profile = str(uuid.uuid4())
    assert _job(1, "compose", {"profile_id": profile, "first_edition": True}).first_edition
    assert not _job(2, "compose", {"profile_id": profile}).first_edition


async def test_first_edition_refresh_waits_for_every_source(
    monkeypatch,
) -> None:
    """A first edition gets a real budget and NO grace period.

    The grace ended the wait just after the fastest source reported, so a fresh account composed
    its first paper from one source: one story in a four-page shell with an empty picture frame
    (2026-12-02). A cold source measures ~50 s, so the ceiling is minutes; the routine pre-compose
    refresh keeps its own 20 s and no grace, unchanged.
    """
    import httpx2 as httpx
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.services import refresh
    from app.worker import _refresh

    deadlines = []
    grace_periods = []

    async def record(*args, **kwargs):
        deadlines.append(kwargs["deadline_s"])
        grace_periods.append(kwargs["settle_after_s"])
        return []

    monkeypatch.setattr(refresh, "refresh_profile_sources", record)
    async with httpx.AsyncClient() as client:
        args = (async_sessionmaker(), uuid.uuid4(), uuid.uuid4(), {}, client, None, None)
        await _refresh(*args)
        await _refresh(*args, first_edition=True)
    assert deadlines == [refresh.DEFAULT_DEADLINE_S, refresh.FIRST_EDITION_DEADLINE_S]
    assert grace_periods == [None, None]
    assert refresh.FIRST_EDITION_DEADLINE_S >= 120.0, (
        "a cold pool needs minutes: one 20-post source measures ~50 s"
    )


def test_a_manual_press_refreshes_only_for_an_empty_pool_or_a_first_edition() -> None:
    """ADR-0009 am. 01: a non-empty pool composes as it stands; a background ingest finishes.

    An empty pool still waits (an empty edition must never print), a first edition gets the
    long cold budget, and scheduled/catch-up composes never refresh (their ingest ran earlier).
    """
    from app.worker import refreshes_before_compose

    assert refreshes_before_compose(trigger="manual", first_edition=True, pool_empty=True)
    assert refreshes_before_compose(trigger="manual", first_edition=False, pool_empty=True)
    assert not refreshes_before_compose(trigger="manual", first_edition=False, pool_empty=False)
    assert not refreshes_before_compose(trigger="schedule", first_edition=False, pool_empty=True)
    assert not refreshes_before_compose(trigger="catchup", first_edition=False, pool_empty=True)
