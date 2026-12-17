"""The worker's picture stage: the scheduled ingest and the first edition pay their own slices.

RED before (2026-12-17, `90565a148`): `_run_compose` and `_run_ingest` handed the pictures pass
`http=None` (the tick's own client is built and closed inside `_refresh`), and the pass returned
before reading a picture — a cold first edition decoded zero pictures in production.
"""

from __future__ import annotations

import datetime
import uuid
from typing import cast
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
