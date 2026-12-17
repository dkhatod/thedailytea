"""The gate that makes the decoupled measurement hold (ADR-0136).

The ingest writes the version fast and never decodes; the decode is a pass that pays the paper's
debt where no reader is waiting. These falsifiers pin that boundary, the one the whole redesign
stands on:

- a *scheduled* ingest just fed new versions into the debt, so it pays a slice in the background;
- a *repeat* compose pays nothing — the store is warm from that background pass;
- a *first* edition is the one compose on the reader's path with an empty pool, so it pays a slice.

RED before the decoupling: the decode ran on the ingest's critical path and the manual compose
re-decoded pictures the store already answered.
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


def _job(job_id: int, trigger: str, *, first_edition: bool = False, source: bool = False) -> _Job:
    profile = uuid.uuid4()
    source_id = uuid.uuid4() if source else None
    return _Job(
        id=job_id,
        kind="ingest" if source else "compose",
        profile_id=profile,
        trigger=trigger,
        slot=None,
        source_id=source_id,
        first_edition=first_edition,
    )


async def _drive_ingest(monkeypatch: pytest.MonkeyPatch, job: _Job, pay_owed: AsyncMock) -> None:
    user_id = uuid.uuid4()
    monkeypatch.setattr("app.worker._fetch_one", AsyncMock())
    monkeypatch.setattr("app.worker._refresh", AsyncMock())
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    await _run_ingest(
        MagicMock(),  # session_factory
        cast("AsyncMock", AsyncMock()),  # session
        job,
        user_id,
        "worker",
        _now(),
        None,  # plugins
        None,  # http
        datetime.timedelta(),  # lead
        None,  # secrets_key
        1,  # attempt
    )


@pytest.mark.asyncio()
async def test_a_scheduled_ingest_maintains_pictures_off_the_path(monkeypatch):
    """A scheduled ingest just fed the debt: it pays a slice off the reader's path."""
    from app.services.picture_owed import OWED_PER_INGEST

    pay_owed = AsyncMock()
    monkeypatch.setattr("app.worker.pay_owed_for_paper", pay_owed)
    await _drive_ingest(monkeypatch, _job(1, "schedule", source=True), pay_owed)
    pay_owed.assert_awaited_once()
    call = pay_owed.await_args
    assert call is not None
    kwargs = call.kwargs
    assert kwargs["limit"] == OWED_PER_INGEST
    assert kwargs["user_id"] is not None


@pytest.mark.asyncio()
async def test_a_manual_ingest_pays_nothing(monkeypatch):
    """A manual 'Fetch now' is the reader's request; it does not also run the background pass."""
    pay_owed = AsyncMock()
    monkeypatch.setattr("app.worker.pay_owed_for_paper", pay_owed)
    await _drive_ingest(monkeypatch, _job(2, "manual", source=True), pay_owed)
    pay_owed.assert_not_awaited()


async def _drive_compose(monkeypatch: pytest.MonkeyPatch, job: _Job, pay_owed: AsyncMock) -> None:
    user_id = uuid.uuid4()
    monkeypatch.setattr("app.worker._refresh", AsyncMock())
    monkeypatch.setattr(
        "app.services.compose.ComposeService.compose", AsyncMock(return_value=uuid.uuid4())
    )
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    await _run_compose(
        MagicMock(),  # session_factory
        cast("AsyncMock", AsyncMock()),  # session
        job,
        user_id,
        "worker",
        _now(),
        None,  # plugins
        None,  # http
        datetime.timedelta(),  # lead
        None,  # secrets_key
        1,  # attempt
    )


@pytest.mark.asyncio()
async def test_a_first_edition_compose_maintains_a_bounded_slice(monkeypatch):
    """A first edition is the one compose on the path with an empty pool, so it pays a slice."""
    from app.services.picture_owed import OWED_PER_COMPOSE

    pay_owed = AsyncMock()
    monkeypatch.setattr("app.worker.pay_owed_for_paper", pay_owed)
    await _drive_compose(monkeypatch, _job(3, "manual", first_edition=True), pay_owed)
    pay_owed.assert_awaited_once()
    call = pay_owed.await_args
    assert call is not None
    kwargs = call.kwargs
    # The on-path allowance: the default, smaller than the background pass.
    assert kwargs.get("limit", OWED_PER_COMPOSE) == OWED_PER_COMPOSE


@pytest.mark.asyncio()
async def test_a_repeat_compose_measures_nothing(monkeypatch):
    """The bloat cut: a repeat manual compose re-decodes nothing — the store is warm."""
    pay_owed = AsyncMock()
    monkeypatch.setattr("app.worker.pay_owed_for_paper", pay_owed)
    await _drive_compose(monkeypatch, _job(4, "manual"), pay_owed)
    pay_owed.assert_not_awaited()


@pytest.mark.asyncio()
async def test_a_scheduled_ingest_gives_the_pictures_pass_a_client(monkeypatch):
    """RED before: the tick handed `http=None` to a pass that returns at once on a missing client.

    `_refresh` builds and closes its own client, so in production the scheduled ingest's picture
    pass read zero pictures; the pass needs a client of its own when the tick has none.
    """
    pay_owed = AsyncMock()
    monkeypatch.setattr("app.worker.pay_owed_for_paper", pay_owed)
    await _drive_ingest(monkeypatch, _job(5, "schedule", source=True), pay_owed)
    kwargs = pay_owed.await_args.kwargs  # type: ignore[union-attr]
    assert kwargs.get("http") is not None, "the pictures pass got no client"
    passes = kwargs.get("passes")
    assert passes is not None and passes.cutouts is True, "the background pass pays the full set"


@pytest.mark.asyncio()
async def test_a_first_edition_compose_gives_the_pictures_pass_a_client_and_cheap_passes(
    monkeypatch,
):
    """RED before: no client (the pass no-ops) and no cheap-pass split (matte 31.1 s on the path)."""
    pay_owed = AsyncMock()
    monkeypatch.setattr("app.worker.pay_owed_for_paper", pay_owed)
    await _drive_compose(monkeypatch, _job(6, "manual", first_edition=True), pay_owed)
    kwargs = pay_owed.await_args.kwargs  # type: ignore[union-attr]
    assert kwargs.get("http") is not None, "the first-edition pictures pass got no client"
    passes = kwargs.get("passes")
    assert passes is not None
    assert passes.cutouts is False, "the reader's slice must not spend the matting model"
    assert passes.enlarge is False, "the reader's slice must not spend the upscaler"
