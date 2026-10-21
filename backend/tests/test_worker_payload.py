"""The worker reads a job's kind and payload (no database)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest

from app.worker import _job


def test_job_payload_is_read_as_decoded_json() -> None:
    """`jobs.payload` is jsonb, so psycopg returns a dict. Calling `json.loads`
    on it failed every compose job with `bad_payload`; a JSON string still works."""
    pid = uuid.uuid4()
    assert _job(1, "compose", {"profile_id": str(pid)}).profile_id == pid
    assert _job(1, "compose", f'{{"profile_id": "{pid}"}}').profile_id == pid


def test_a_payload_without_a_trigger_is_manual() -> None:
    # Jobs queued before the scheduler existed carry only the paper.
    job = _job(1, "compose", {"profile_id": str(uuid.uuid4())})
    assert job.trigger == "manual"
    assert job.slot is None


def test_a_scheduled_payload_carries_its_slot() -> None:
    slot = datetime(2026, 10, 13, 11, 0, tzinfo=UTC)
    job = _job(
        1,
        "compose",
        {"profile_id": str(uuid.uuid4()), "trigger": "schedule", "slot": slot.isoformat()},
    )
    assert job.trigger == "schedule"
    assert job.slot == slot


@pytest.mark.parametrize("payload", [None, 3, ["x"]])
def test_a_non_object_payload_is_a_type_error(payload: object) -> None:
    with pytest.raises(TypeError):
        _job(1, "compose", payload)


def test_a_payload_without_a_profile_is_a_key_error() -> None:
    with pytest.raises(KeyError):
        _job(1, "compose", {})


@pytest.mark.parametrize(
    ("kind", "extra"),
    [("reindex", {}), ("compose", {"trigger": "whenever"})],
)
def test_an_unknown_kind_or_trigger_is_a_value_error(kind: str, extra: dict) -> None:
    with pytest.raises(ValueError):
        _job(1, kind, {"profile_id": str(uuid.uuid4()), **extra})
