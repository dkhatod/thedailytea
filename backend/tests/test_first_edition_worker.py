"""First-edition job identity and refresh budget."""

import uuid

from app.worker import _job


def test_first_edition_payload_is_distinct_from_normal_manual_compose() -> None:
    profile = str(uuid.uuid4())
    assert _job(1, "compose", {"profile_id": profile, "first_edition": True}).first_edition
    assert not _job(2, "compose", {"profile_id": profile}).first_edition


async def test_first_edition_refresh_has_more_time_without_changing_normal_refresh(
    monkeypatch,
) -> None:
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
    assert deadlines == [refresh.DEFAULT_DEADLINE_S, 30.0]
    assert grace_periods == [None, 10.0]
