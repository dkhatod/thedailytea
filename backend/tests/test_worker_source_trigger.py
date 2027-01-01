"""A source-scoped fetch-now ingest without a trigger is manual, never scheduled."""

from __future__ import annotations

import uuid

from app.worker import _job


def test_a_source_scoped_ingest_without_a_trigger_is_manual() -> None:
    job = _job(
        1,
        "ingest",
        {"profile_id": str(uuid.uuid4()), "source_id": str(uuid.uuid4())},
    )
    assert job.trigger == "manual"


def test_a_paper_ingest_without_a_trigger_stays_scheduled() -> None:
    job = _job(1, "ingest", {"profile_id": str(uuid.uuid4())})
    assert job.trigger == "schedule"
