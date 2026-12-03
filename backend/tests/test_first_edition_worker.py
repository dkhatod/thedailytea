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
    import httpx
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


def test_only_a_first_edition_waits_for_a_fetch() -> None:
    """A normal compose prints the pool as it stands; refreshing here cost 20 s every time.

    The reader's "compose now" used to re-fetch every source and cancel it at the deadline, so
    the paper waited on work whose result it mostly threw away (measured 2026-12-02: 20 s of a
    95 s compose, every source cancelled mid-flight). The scheduler's ingest job fetches at
    slot - lead, and one source can be fetched from its own screen, so the compose owes nothing.
    """
    from app.worker import refreshes_before_compose

    assert refreshes_before_compose(trigger="manual", first_edition=True), "the pool is empty"
    assert not refreshes_before_compose(trigger="manual", first_edition=False)
    assert not refreshes_before_compose(trigger="schedule", first_edition=False)
