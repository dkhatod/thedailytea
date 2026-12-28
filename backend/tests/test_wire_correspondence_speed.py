"""Wire correspondence fast-path parity and no-reencode witnesses."""

from __future__ import annotations

import gzip
import json
from typing import Any

import pytest

from app.services import artifact_verify, reader_plan


def _plan(value: Any) -> dict[str, Any]:
    return {
        "schema_version": "16",
        "edition_id": "00000000-0000-4000-8000-000000000123",
        "frame_id": "a4",
        "palette": value,
        "pages": [
            {"n": 1, "role": "body", "primitives": [{"type": "text", "lines": ["one"]}]},
            {"n": 2, "role": "body", "primitives": [{"type": "text", "lines": ["two"]}]},
        ],
    }


def _rows(
    plan: dict[str, Any], mutate_page: int | None = None, wire_body: Any = None
) -> list[dict[str, Any]]:
    wires = reader_plan.wire_artifacts(plan)
    rows: list[dict[str, Any]] = []
    for page_n, artifact in sorted(wires.items()):
        body = artifact.gzip
        if mutate_page == page_n and wire_body is not None:
            body = gzip.compress(wire_body, mtime=0)
        rows.append({"frame_id": "a4", "page_n": page_n, "gzip": body, "etag": artifact.etag})
    return rows


def test_wire_correspondence_does_not_reencode_canonical_wires(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    plan = _plan({"ink": "#000"})
    rows = _rows(plan)
    calls = 0
    original = reader_plan.json_bytes

    def counting(document: Any) -> bytes:
        nonlocal calls
        calls += 1
        return original(document)

    monkeypatch.setattr(reader_plan, "json_bytes", counting)
    assert artifact_verify.verify_wire_plan_correspondence({"a4": plan}, rows) == []
    assert calls == len(rows)


@pytest.mark.parametrize(
    ("expected", "written"),
    [
        (1, 1.0),
        (1.0, 1),
        (True, 1),
        (1, True),
        (0.0, -0.0),
        (-0.0, 0.0),
        (1.5, 2.5),
        (float("nan"), float("nan")),
        (float("inf"), float("inf")),
        (float("-inf"), float("-inf")),
        (float("inf"), float("-inf")),
        ("a", "b"),
        (None, False),
        ([1, 2], [1, 2]),
        ({"a": 1, "b": [2]}, {"b": [2], "a": 1}),
        ({"a": [1]}, {"a": [1.0]}),
        ({"a": 1}, {"a": 1, "b": None}),
    ],
)
def test_wire_correspondence_matches_canonical_byte_equality(expected: Any, written: Any) -> None:
    plan = _plan(expected)
    projected = reader_plan.reader_plan(plan)
    slice_n = 1
    expected_slice = reader_plan.slice_plan(projected, slice_n)
    assert expected_slice is not None
    want = reader_plan.json_bytes(expected_slice)
    written_slice = {**expected_slice, "palette": written}
    body = reader_plan.json_bytes(written_slice)
    decoded = json.loads(body)
    reference_matches = reader_plan.json_bytes(decoded) == want
    rows = _rows(plan, mutate_page=slice_n, wire_body=body)
    failures = artifact_verify.verify_wire_plan_correspondence({"a4": plan}, rows)
    assert (failures == []) is reference_matches


def test_wire_correspondence_accepts_key_order_and_whitespace_but_rejects_non_object() -> None:
    plan = _plan({"ink": "#000"})
    projected = reader_plan.reader_plan(plan)
    expected = reader_plan.slice_plan(projected, 1)
    assert expected is not None
    pretty = json.dumps(expected, sort_keys=False, indent=2, ensure_ascii=False).encode()
    assert (
        artifact_verify.verify_wire_plan_correspondence(
            {"a4": plan}, _rows(plan, mutate_page=1, wire_body=pretty)
        )
        == []
    )
    rows = _rows(plan, mutate_page=1, wire_body=b"[1, 2]")
    failures = artifact_verify.verify_wire_plan_correspondence({"a4": plan}, rows)
    assert [(one.code, one.page_n) for one in failures] == [("wire_mismatch", 1)]


def test_wire_correspondence_invalid_vectors_keep_their_failure_codes() -> None:
    plan = _plan({"ink": "#000"})
    rows = _rows(plan)
    bad_page = [{**rows[0], "page_n": True}]
    assert [
        (one.code, one.frame)
        for one in artifact_verify.verify_wire_plan_correspondence({"a4": plan}, bad_page)
    ] == [("wire_invalid", "a4")]
    unknown_frame = [{**rows[0], "frame_id": "phone"}]
    assert [
        (one.code, one.frame)
        for one in artifact_verify.verify_wire_plan_correspondence({"a4": plan}, unknown_frame)
    ] == [("wire_invalid", "phone")]
    bad_gzip = [{**rows[0], "gzip": b"not gzip"}]
    assert [
        (one.code, one.page_n)
        for one in artifact_verify.verify_wire_plan_correspondence({"a4": plan}, bad_gzip)
    ] == [("wire_invalid", 0)]
