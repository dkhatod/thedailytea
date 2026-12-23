"""Brotli storage packing and item payload selection."""

from __future__ import annotations

import json
from pathlib import Path

import brotli
import pytest

from app.core.storage_codec import canonical_json, pack_bytes, pack_json, unpack_bytes, unpack_json
from app.repositories.item_payload import open_at, payload_object, payload_storage

ROOT = Path(__file__).resolve().parents[2]


def test_canonical_json_packing_round_trips_and_shrinks_a_real_plan() -> None:
    plan = json.loads((ROOT / "frontend/src/lib/curated/fixtures/lead.json").read_text())
    packed = pack_json(plan)
    assert unpack_json(packed) == plan
    raw = canonical_json(plan)
    assert len(packed) < len(raw)
    assert packed == pack_json(plan)
    assert unpack_bytes(pack_bytes(raw)) == raw
    with pytest.raises(brotli.error):
        unpack_json(b"not-brotli")


def test_item_payload_storage_compresses_only_when_the_row_shrinks() -> None:
    body = {
        "title": "Harbour",
        "body": [
            {"kind": "paragraph", "text": "The harbour board met on Tuesday. " * 120},
            {"kind": "image", "url": "https://example.test/a.jpg"},
        ],
        "open_at": "2026-11-13T07:00:00+00:00",
    }
    plain, packed = payload_storage(body)
    assert packed is not None and plain == "{}"
    raw = json.dumps(
        body, default=str, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    assert len(packed) < len(raw)
    assert payload_object({}, packed) == body
    empty_plain, empty_packed = payload_storage({})
    assert empty_packed is None
    assert payload_object(json.loads(empty_plain), None) == {}
    assert open_at(body) == "2026-11-13T07:00:00+00:00"
    assert open_at({}) is None
    assert payload_object(None, None) == {}
