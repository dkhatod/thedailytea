"""One row per compose family per job: the vocabulary, the refusal and the seam.

The eight compose families are timed inside the curated composer where the work is already
wrapped, handed out through `on_stage(name, ms)` and aggregated once per compose job; the
worker turns the aggregate into `compose.*` job spans. The recorder accepts only the fixed
vocabulary — no desk, candidate or content string ever becomes a stage name.
"""

from __future__ import annotations

import os
import tempfile
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from app.compose_families import FAMILIES
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.common import Reason
from app.curated.editor.plan import PlanSet, PlanVariant, make_plan
from app.curated.flow import stage_timer
from app.curated.flow.stage_timer import StageTotals, timed
from app.services import curated_compose
from app.telemetry import PerformanceRecorder
from app.telemetry_cli import query_report
from app.telemetry_stages import ALLOWED_STAGES, COMPOSE_STAGES
from app.worker import _Job, _run_compose
from app.worker_telemetry import JobTelemetry
from tests.curated_editor_fixtures import edition
from tests.wall_fixtures import FORM_DESK, MOODBOARD_DESK, videos, walled_style


def test_the_compose_vocabulary_is_exactly_the_eight_families() -> None:
    assert len(FAMILIES) == 8
    assert frozenset(FAMILIES) == COMPOSE_STAGES
    assert all(name.startswith("compose.") for name in FAMILIES)
    assert COMPOSE_STAGES <= ALLOWED_STAGES
    # No bare family name and no wildcard-able prefix: family == full stage name.
    assert not {"facts", "editorial", "compose.", "compose.desk", "compose.item"} & ALLOWED_STAGES


def test_the_recorder_refuses_a_stage_outside_the_family_list() -> None:
    directory = tempfile.TemporaryDirectory(dir=os.path.join(os.sep, "tmp"))
    recorder = PerformanceRecorder(Path(directory.name), worker_id="stages", kinds="jobs")
    recorder.start()
    try:
        recorder.span("41", FAMILIES[0], 12, "ok")
        recorder.span("41", "compose.desk.news", 99, "ok")
        recorder.span("41", "facts", 99, "ok")
        recorder.span("41", "compose.item.123", 99, "ok")
        deadline = time.monotonic() + 5
        result: dict[str, Any] = {}
        while time.monotonic() < deadline:
            result = query_report(recorder.socket_path, "41")
            if result.get("spans"):
                break
            time.sleep(0.02)
        assert [span["stage"] for span in result["spans"]] == [FAMILIES[0]]
        assert result["dropped"] >= 3
    finally:
        recorder.close()
        directory.cleanup()


def test_job_telemetry_stages_emits_one_row_per_family() -> None:
    recorder = MagicMock()
    telemetry = JobTelemetry(recorder, 77)
    mapping = {name: index for index, name in enumerate(FAMILIES)}
    telemetry.stages(mapping, "ok")
    rows = [(call.args[1], call.args[2], call.args[3]) for call in recorder.span.call_args_list]
    assert sorted(rows) == sorted((name, index, "ok") for index, name in enumerate(FAMILIES))
    assert all(call.args[0] == "77" for call in recorder.span.call_args_list)


def test_job_telemetry_stages_without_a_recorder_is_a_no_op() -> None:
    telemetry = JobTelemetry(None, 77)
    assert telemetry.stages(dict.fromkeys(FAMILIES, 1), "failed") is None


async def test_the_composer_reports_each_family_once_per_compose_job(monkeypatch) -> None:
    items = videos(8)
    style = walled_style(FORM_DESK, MOODBOARD_DESK)
    plan = make_plan(
        edition(*items, source_desks={"src1": "clips"}), cut_rule=HOUSE_RULE, style=style
    )
    facts = {item.item_id: item for item in items}
    reason = Reason(kind="editor", code="test.incumbent", params={})
    variants = PlanSet((PlanVariant(plan, "incumbent", reason, reason),))
    profile: Any = SimpleNamespace(
        id=uuid.uuid4(), user_id=uuid.uuid4(), name="Reader", schedule=None, composer="curated"
    )
    service = curated_compose.CuratedComposeService(AsyncMock(), user_id=profile.user_id)
    service._reads = MagicMock()
    service._reads.load_sources = AsyncMock(return_value=[])
    service._reads.load_pool = AsyncMock(
        return_value=SimpleNamespace(candidates=[], refused_counts={})
    )
    monkeypatch.setattr(service, "facts", AsyncMock(return_value=(facts, [])))
    monkeypatch.setattr(service, "editorial_set", AsyncMock(return_value=variants))
    monkeypatch.setattr(
        curated_compose, "edition_header", AsyncMock(return_value=(1, date(2026, 12, 17), {}))
    )
    monkeypatch.setattr(curated_compose, "load_style", lambda name: style)
    monkeypatch.setattr(curated_compose, "followed_style", AsyncMock(return_value=style))
    monkeypatch.setattr(curated_compose, "goodbye_words", lambda *_args, **_kw: "")
    seen: list[tuple[str, int]] = []

    def on_stage(name: str, ms: int) -> None:
        seen.append((name, ms))

    await service.run(profile, now=datetime(2026, 12, 17, tzinfo=UTC), on_stage=on_stage)
    names = [name for name, _ in seen]
    assert set(names) == set(FAMILIES), "all eight families reported"
    assert len(names) == len(FAMILIES), "aggregated: once per family per compose job, not per call"
    assert all(isinstance(ms, int) and ms >= 0 for _, ms in seen)


async def test_run_compose_sums_family_reports_into_one_row_each(monkeypatch) -> None:
    async def compose(self, profile_id, *, now, trigger, request_key=None):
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

    async def compose(self, profile_id, *, now, trigger, request_key=None):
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

    async def compose(self, profile_id, *, now, trigger, request_key=None):
        handed.append(self._on_stage)
        with StageTotals(self._on_stage) as totals:
            with timed(totals.sink, FAMILIES[0]):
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

    async def compose(self, profile_id, *, now, trigger, request_key=None):
        with StageTotals(self._on_stage) as totals:
            with timed(totals.sink, FAMILIES[0]):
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
