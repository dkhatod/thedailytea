"""The curated exhibit refusal through the worker job boundary."""

import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest

from app.worker import _Job, _run_compose


async def test_real_oversized_exhibit_fails_job_and_rolls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services.curated_compose import compose_plans
    from tests.test_curated_exhibit import STYLE, _plan, _story_facts

    plan = _plan("reading")
    assert plan.lead is not None
    facts = _story_facts()
    lead = facts[plan.lead]
    facts[plan.lead] = lead.model_copy(update={"title": " ".join(["Democracy"] * 500)})

    async def compose_input(*args: object, **kwargs: object) -> None:
        compose_plans(style=STYLE, editorial=plan, facts=facts, frames=("phone",))

    finish = AsyncMock(return_value=True)
    monkeypatch.setattr("app.services.compose.ComposeService.compose", compose_input)
    monkeypatch.setattr("app.services.jobs.finish_job", finish)
    session = AsyncMock()
    job = _Job(979, "compose", uuid.uuid4(), "schedule", None)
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
    session.commit.assert_not_awaited()
    assert finish.await_args is not None
    assert finish.await_args.kwargs["error"] == "curated-failed"
    assert finish.await_args.kwargs["result"] == {
        "reason": {
            "kind": "composer",
            "code": "curated-failed",
            "params": {"stage": "compose", "error": "exhibit_plate_too_tall"},
        }
    }
