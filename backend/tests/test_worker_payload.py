"""The worker reads a compose job's payload (no database)."""

from __future__ import annotations

import uuid

import pytest

from app.worker import _job_profile_id


def test_job_payload_is_read_as_decoded_json() -> None:
    """`jobs.payload` is jsonb, so psycopg returns a dict. Calling `json.loads`
    on it failed every compose job with `bad_payload`; a JSON string still works."""
    pid = uuid.uuid4()
    assert _job_profile_id({"profile_id": str(pid)}) == pid
    assert _job_profile_id(f'{{"profile_id": "{pid}"}}') == pid


@pytest.mark.parametrize("payload", [None, 3, ["x"]])
def test_a_non_object_payload_is_a_type_error(payload: object) -> None:
    with pytest.raises(TypeError):
        _job_profile_id(payload)


def test_a_payload_without_a_profile_is_a_key_error() -> None:
    with pytest.raises(KeyError):
        _job_profile_id({})
