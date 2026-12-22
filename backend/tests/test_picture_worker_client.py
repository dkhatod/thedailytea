"""The worker's picture stage: the scheduled ingest and the first edition pay their own slices.

RED before (2026-12-17, `90565a148`): `_run_compose` and `_run_ingest` handed the pictures pass
`http=None` (the tick's own client is built and closed inside `_refresh`), and the pass returned
before reading a picture — a cold first edition decoded zero pictures in production.
"""

from __future__ import annotations

import datetime
import uuid
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.worker import _Job, _run_compose, _run_ingest


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


@pytest.mark.asyncio()
async def test_a_scheduled_ingest_pays_the_background_slice(monkeypatch):
    pay = AsyncMock()
    monkeypatch.setattr("app.worker.pay_background", pay)
    monkeypatch.setattr("app.worker._fetch_one", AsyncMock())
    monkeypatch.setattr("app.worker._refresh", AsyncMock())
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    job = _Job(
        id=1,
        kind="ingest",
        profile_id=uuid.uuid4(),
        trigger="schedule",
        slot=None,
        source_id=uuid.uuid4(),
    )
    await _run_ingest(
        MagicMock(),  # session_factory
        cast("AsyncMock", AsyncMock()),  # session
        job,
        uuid.uuid4(),
        "worker",
        _now(),
        None,  # plugins
        None,  # http: production hands none; the pass builds its own client
        datetime.timedelta(),
        None,
        1,
    )
    pay.assert_awaited_once()
    call = pay.await_args
    assert call is not None
    assert call.kwargs["http"] is None


@pytest.mark.asyncio()
async def test_a_first_edition_compose_pays_the_cheap_slice(monkeypatch):
    pay = AsyncMock()
    monkeypatch.setattr("app.worker.pay_first_edition", pay)
    monkeypatch.setattr("app.worker._refresh", AsyncMock())
    monkeypatch.setattr(
        "app.services.compose.ComposeService.compose", AsyncMock(return_value=uuid.uuid4())
    )
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    job = _Job(
        id=2,
        kind="compose",
        profile_id=uuid.uuid4(),
        trigger="manual",
        slot=None,
        first_edition=True,
    )
    await _run_compose(
        MagicMock(),  # session_factory
        cast("AsyncMock", AsyncMock()),  # session
        job,
        uuid.uuid4(),
        "worker",
        _now(),
        None,  # plugins
        None,  # http
        datetime.timedelta(),
        None,
        1,
    )
    pay.assert_awaited_once()


async def test_a_guarded_client_cap_is_a_refusal_and_the_pass_builds_at_the_decode_ceiling(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """RED before: 5 MB client cap vs 8 MB decode cap turned a 5-8 MB picture into a retry.

    `_whole_from` caught `ResponseTooLargeError` as a generic `httpx.HTTPError` (a transport
    failure, retried every slice) and `pay_owed_for_paper(http=None)` built the client at the
    fetch layer's 5 MB default while the decode's own ceiling is 8 MB.
    """
    import httpx2 as httpx

    from app.fetch import DEFAULT_MAX_BYTES, ResponseTooLargeError, build_client
    from app.services.picture_owed import pay_owed_for_paper
    from app.services.picture_sizes import MAX_DECODE_BYTES, _whole_from

    body = b"\x89PNG" + b"0" * (6 * 1024 * 1024)

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=body)

    async def allow(_host: str, _port: int) -> list[str]:
        return ["93.184.216.34"]

    async with build_client(
        max_bytes=DEFAULT_MAX_BYTES, inner=httpx.MockTransport(handler), resolver=allow
    ) as small:
        refused = await _whole_from(small)("https://img.test/six-meg.jpg")
    assert refused.refused is True, "a cap is a cost decision, never a transport failure"
    assert refused.body is None

    async with build_client(
        max_bytes=MAX_DECODE_BYTES, inner=httpx.MockTransport(handler), resolver=allow
    ) as big:
        read = await _whole_from(big)("https://img.test/six-meg.jpg")
    assert read.body is not None and len(read.body) == len(body)
    assert read.refused is False

    import app.fetch as fetch_layer
    import app.services.picture_owed as owed

    captured: dict[str, Any] = {}

    def fake_build_client(**kwargs: Any) -> httpx.AsyncClient:
        captured.update(kwargs)
        return build_client(inner=httpx.MockTransport(handler), resolver=allow)

    async def fake_pay_owed(session: Any, *, user_id: Any, fetch: Any, limit: Any, passes: Any):
        return {"owed": 0, "measured": 0, "known": 0, "failed": 0}

    monkeypatch.setattr(fetch_layer, "build_client", fake_build_client)
    monkeypatch.setattr(owed, "pay_owed", fake_pay_owed)
    await pay_owed_for_paper(cast(Any, object()), user_id=uuid.uuid4(), http=None)
    assert captured.get("max_bytes") == MAX_DECODE_BYTES, (
        "the pass's own client must allow the decode's ceiling, not the fetch layer's default"
    )
    assert ResponseTooLargeError.__name__ == "ResponseTooLargeError"


@pytest.mark.asyncio()
async def test_a_compose_hands_the_plan_the_page_need_join_point(monkeypatch):
    """RED before: the plan existed only after the pass — nothing paid what the page printed."""
    compose = AsyncMock(return_value=uuid.uuid4())
    monkeypatch.setattr("app.services.compose.ComposeService.compose", compose)
    monkeypatch.setattr("app.worker.pay_first_edition", AsyncMock())
    monkeypatch.setattr("app.worker._refresh", AsyncMock())
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    job = _Job(
        id=3,
        kind="compose",
        profile_id=uuid.uuid4(),
        trigger="manual",
        slot=None,
        first_edition=True,
    )
    await _run_compose(
        MagicMock(),
        cast("AsyncMock", AsyncMock()),
        job,
        uuid.uuid4(),
        "worker",
        _now(),
        None,
        None,
        datetime.timedelta(),
        None,
        1,
    )
    compose.assert_awaited_once()
    call = compose.await_args
    assert call is not None
    hook = call.kwargs["after_plan"]
    assert callable(hook), "compose must be given the page-need hook"
    assert call.kwargs["request_key"] == "job:3"
    # A warm (non-first) compose stays at 0 ms pictures: the background pass pays its debt.
    compose.reset_mock()
    warm = _Job(id=4, kind="compose", profile_id=uuid.uuid4(), trigger="schedule", slot=None)
    await _run_compose(
        MagicMock(),
        cast("AsyncMock", AsyncMock()),
        warm,
        uuid.uuid4(),
        "worker",
        _now(),
        None,
        None,
        datetime.timedelta(),
        None,
        1,
    )
    assert compose.await_args is not None
    assert compose.await_args.kwargs.get("after_plan") is None
