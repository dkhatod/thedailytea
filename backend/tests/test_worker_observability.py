"""Job failure diagnostics are useful without logging exception contents."""

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.core.errors import AppError
from app.logging_utils import safe_exception
from app.main import _JsonFormatter
from app.worker import _Job, _run_compose, work_tick


class _PageLimitError(AppError):
    """A structured compose failure the worker must record by its code only."""

    code = "edition_page_limit"
    http_status = 422


def test_database_error_exposes_only_safe_sqlstate() -> None:
    error = RuntimeError("private article")
    error.orig = type("DatabaseError", (), {"sqlstate": "42703"})()  # type: ignore[attr-defined]
    result = safe_exception(error)
    assert result["sqlstate"] == "42703"
    assert "private article" not in json.dumps(result)


async def test_worker_commits_repairs_even_when_no_job_is_claimed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from unittest.mock import MagicMock

    user = uuid.uuid4()
    session = AsyncMock()
    users = MagicMock()
    users.all.return_value = [(user,)]
    session.execute.return_value = users
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=session)
    context.__aexit__ = AsyncMock(return_value=None)
    monkeypatch.setattr("app.services.jobs.reap_stale_running", AsyncMock(return_value=[]))
    monkeypatch.setattr("app.services.scheduler.schedule_due", AsyncMock())
    monkeypatch.setattr("app.services.jobs.claim_next", AsyncMock(return_value=None))

    await work_tick(MagicMock(return_value=context), "worker", now=datetime.now(UTC))

    assert session.commit.await_count == 2  # scheduler and possible claim repair


async def test_compose_failure_emits_safe_correlated_event(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(*args: object, **kwargs: object) -> None:
        raise ValueError("private article password=secret123")

    finish = AsyncMock()
    monkeypatch.setattr("app.services.compose.ComposeService.compose", fail)
    monkeypatch.setattr("app.services.jobs.finish_job", finish)
    session = AsyncMock()
    job = _Job(976, "compose", uuid.uuid4(), "schedule", None)
    with caplog.at_level(logging.ERROR, logger="app.worker"):
        await _run_compose(
            AsyncMock(),
            session,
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
    event = json.loads(_JsonFormatter().format(caplog.records[-1]))
    assert event["job_id"] == 976
    assert event["job_kind"] == "compose"
    assert event["stage"] == "compose"
    assert event["outcome"] == "failed"
    assert event["exception"]["type"] == "ValueError"
    assert "private article" not in json.dumps(event)
    assert "secret123" not in json.dumps(event)
    assert finish.await_args is not None
    assert finish.await_args.kwargs["error"] == "compose_failed"


async def test_compose_lost_claim_is_not_reported_as_job_success(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setattr(
        "app.services.compose.ComposeService.compose", AsyncMock(return_value=uuid.uuid4())
    )
    monkeypatch.setattr("app.services.jobs.finish_job", AsyncMock(return_value=False))
    job = _Job(978, "compose", uuid.uuid4(), "schedule", None)
    with caplog.at_level(logging.INFO, logger="app.worker"):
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
    messages = [record.getMessage() for record in caplog.records]
    assert "compose job succeeded" not in messages
    assert "job claim lost" in messages


async def test_page_limit_failure_rolls_back_and_records_its_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fail(*args: object, **kwargs: object) -> None:
        raise _PageLimitError("This paper exceeds the page limit.")

    finish = AsyncMock()
    monkeypatch.setattr("app.services.compose.ComposeService.compose", fail)
    monkeypatch.setattr("app.services.jobs.finish_job", finish)
    session = AsyncMock()
    job = _Job(977, "compose", uuid.uuid4(), "schedule", None)
    await _run_compose(
        AsyncMock(),
        session,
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
    session.rollback.assert_awaited_once()
    assert finish.await_args is not None
    assert finish.await_args.kwargs["error"] == "edition_page_limit"


async def test_refresh_failure_marks_job_failed_without_leaking_details(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(*args: object, **kwargs: object) -> None:
        raise RuntimeError("private article content")

    finish = AsyncMock()
    monkeypatch.setattr("app.worker._refresh", fail)
    monkeypatch.setattr("app.services.jobs.finish_job", finish)
    session = AsyncMock()
    job = _Job(7, "compose", uuid.uuid4(), "manual", None, first_edition=True)
    with caplog.at_level(logging.ERROR, logger="app.worker"):
        await _run_compose(
            AsyncMock(),
            session,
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
    event = json.loads(_JsonFormatter().format(caplog.records[-1]))
    assert event["stage"] == "refresh"
    assert event["job_id"] == 7
    assert "private article" not in json.dumps(event)
    assert finish.await_args is not None
    assert finish.await_args.kwargs["error"] == "compose_failed"
