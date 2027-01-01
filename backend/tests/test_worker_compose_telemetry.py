"""What a compose job's telemetry rows say: one row per family, its outcome, and the clock.

`_run_compose` hands the curated composer `JobTelemetry.sink`, sums what it reports into one
row per family for the job, and writes them with `totals` — `ok` when the compose commits,
`failed` when it raises. With no recorder bound the sink is `None`, so a telemetry-off compose
pays no stage clock read. The vocabulary and the adapter's own contract are
`test_telemetry_stages.py`.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from app.compose_families import FAMILIES
from app.curated.flow import stage_timer
from app.curated.flow.stage_timer import StageTotals, timed
from app.worker import _Job, _run_compose


async def test_run_compose_sums_family_reports_into_one_row_each(monkeypatch) -> None:
    async def compose(self, profile_id, *, now, trigger, request_key=None, after_plan=None, **_):
        on_stage = self._on_stage
        assert on_stage is not None
        for name in FAMILIES:
            on_stage(name, 4)
        for name in FAMILIES:
            on_stage(name, 6)
        return uuid.uuid4()

    monkeypatch.setattr("app.services.compose.ComposeService.compose", compose)
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    recorder = MagicMock()
    job = _Job(123, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    rows = [
        (call.args[1], call.args[2], call.args[3])
        for call in recorder.span.call_args_list
        if str(call.args[1]).startswith("compose.")
    ]
    assert sorted(rows) == sorted((name, 10, "ok") for name in FAMILIES)


async def test_run_compose_reports_a_failed_outcome_for_each_family(monkeypatch) -> None:
    """A compose that raises after reporting still lands one `failed` row per family."""

    async def compose(self, profile_id, *, now, trigger, request_key=None, after_plan=None, **_):
        on_stage = self._on_stage
        assert on_stage is not None
        for name in FAMILIES:
            on_stage(name, 7)
        raise RuntimeError("compose blew up")

    monkeypatch.setattr("app.services.compose.ComposeService.compose", compose)
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    recorder = MagicMock()
    job = _Job(125, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    rows = [
        (call.args[1], call.args[2], call.args[3])
        for call in recorder.span.call_args_list
        if str(call.args[1]).startswith("compose.")
    ]
    assert sorted(rows) == sorted((name, 7, "failed") for name in FAMILIES)


async def test_run_compose_without_telemetry_never_reads_the_stage_clock(monkeypatch) -> None:
    """No recorder bound: the composer gets no callback and pays no clock read."""
    reads: list[float] = []

    def clock() -> float:
        reads.append(0.0)
        return 0.0

    monkeypatch.setattr(stage_timer, "time", SimpleNamespace(monotonic=clock))
    handed: list[Any] = []

    async def compose(self, profile_id, *, now, trigger, request_key=None, after_plan=None, **_):
        handed.append(self._on_stage)
        with StageTotals(self._on_stage) as totals, timed(totals.sink, FAMILIES[0]):
            pass
        return uuid.uuid4()

    monkeypatch.setattr("app.services.compose.ComposeService.compose", compose)
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    job = _Job(126, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
    )
    assert handed == [None], "no recorder, so the composer is handed no callback"
    assert reads == [], "a compose with telemetry off pays no stage clock read"


async def test_run_compose_with_telemetry_reads_the_stage_clock(monkeypatch) -> None:
    """Sanity for the clock patch above: with a recorder the timer does read it."""
    reads: list[float] = []

    def clock() -> float:
        reads.append(0.0)
        return 0.0

    monkeypatch.setattr(stage_timer, "time", SimpleNamespace(monotonic=clock))
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=True))
    recorder = MagicMock()

    async def compose(self, profile_id, *, now, trigger, request_key=None, after_plan=None, **_):
        with StageTotals(self._on_stage) as totals, timed(totals.sink, FAMILIES[0]):
            pass
        return uuid.uuid4()

    monkeypatch.setattr("app.services.compose.ComposeService.compose", compose)
    job = _Job(127, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        AsyncMock(),
        job,
        uuid.uuid4(),
        "worker",
        datetime.now(UTC),
        None,
        None,
        timedelta(),
        None,
        1,
        telemetry=recorder,
    )
    rows = [
        (call.args[1], call.args[2], call.args[3])
        for call in recorder.span.call_args_list
        if str(call.args[1]).startswith("compose.")
    ]
    assert reads, "the patched clock is live when a recorder is bound"
    assert rows == [(FAMILIES[0], 0, "ok")]
