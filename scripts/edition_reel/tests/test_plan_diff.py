"""Falsifiers for the reel's plan diff, on one real 322-item day.

A diff that keys on page numbers would call a renumbered page a story change. A diff that
compares rendered pixels would call a CSS repaint a decision. These tests use the plan.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
REPO = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))

from plan_diff import day_signature, diff_signatures  # noqa: E402
from reel import diff_reels  # noqa: E402

BUNDLE = REPO / "harness-local" / "review" / "live-2026-11-16-desks.json"
pytestmark = pytest.mark.skipif(not BUNDLE.is_file(), reason="real review bundle is not local")


def bundle() -> dict:
    return json.loads(BUNDLE.read_text())


def signature(document: dict) -> dict:
    return day_signature(document, "a4", engine_sha="test-engine", corpus_sha="test-corpus")


def row_codes(rows: list[dict]) -> set[str]:
    return {row["reason"]["code"] for row in rows}


def test_picture_swap_names_both_pictures() -> None:
    before = signature(bundle())
    after_doc = bundle()
    picture = next(
        primitive
        for page in after_doc["frames"][0]["plan"]["pages"]
        for primitive in page["primitives"]
        if primitive["type"] == "picture" and primitive.get("src")
    )
    old = (picture["item_id"], picture["picture_item_id"], picture["src"])
    picture["picture_item_id"] = "swapped-picture-id"
    picture["src"] = "https://example.invalid/swapped.png"
    after = signature(after_doc)

    rows = diff_signatures(before, after)
    assert "picture_changed" in row_codes(rows)
    changed = next(row for row in rows if row["reason"]["code"] == "picture_changed")
    assert changed["before"] != changed["after"]
    assert "swapped-picture-id" in json.dumps(changed["after"])
    assert old[1] in json.dumps(changed["before"])
    assert "pixel_changed" not in row_codes(rows)


def test_reason_change_keeps_structured_codes() -> None:
    before = signature(bundle())
    after_doc = bundle()
    finding = next(f for f in after_doc["findings"] if f["frame_id"] == "a4" and f.get("code"))
    finding["code"] = "reel.test.reason"
    feature = after_doc["editorial"]["features"][0]
    feature["reasons"] = [{"kind": "signal", "code": "reel.test.signal", "params": {}}]
    after = signature(after_doc)

    rows = diff_signatures(before, after)
    assert "reason_changed" in row_codes(rows)
    changed = next(row for row in rows if row["reason"]["code"] == "reason_changed")
    reason = changed["reason"]
    assert set(reason) >= {"kind", "code", "params"}
    assert reason["kind"] == "reel.diff"
    assert "reel.test.reason" in json.dumps(changed["after"])


def test_pagination_renumber_is_not_a_story_change() -> None:
    before = signature(bundle())
    after_doc = bundle()
    for index, page in enumerate(after_doc["frames"][0]["plan"]["pages"]):
        page["n"] = 100 + index
    after = signature(after_doc)

    assert diff_signatures(before, after) == []


def test_first_reel_marks_baseline_missing() -> None:
    rows = diff_signatures(None, signature(bundle()))
    assert rows
    assert row_codes(rows) == {"baseline_missing"}
    assert rows[0]["reason"]["kind"] == "reel.diff"


def test_pixel_highlight_compares_the_same_frame(tmp_path: Path) -> None:
    previous = tmp_path / "previous"
    current = tmp_path / "current"
    previous.mkdir()
    current.mkdir()
    before = [
        {"day": "d", "frame": "a4", "pixel_sha256": "a4-before"},
        {"day": "d", "frame": "phone", "pixel_sha256": "phone-before"},
    ]
    after = [
        {"day": "d", "frame": "a4", "pixel_sha256": "a4-after"},
        {"day": "d", "frame": "phone", "pixel_sha256": "phone-after"},
    ]
    (previous / "shoot-manifest.json").write_text(json.dumps(before))
    (current / "shoot-manifest.json").write_text(json.dumps(after))
    sig = signature(bundle())
    same = {"d": {"a4": sig, "phone": sig}}
    (previous / "signatures.json").write_text(json.dumps(same))

    rows = diff_reels(
        days=["d"],
        signatures=same,
        previous=previous,
        out=current,
    )
    assert [row["frame"] for row in rows] == ["a4", "phone"]
    assert all(row["reason"]["code"] == "pixel_changed" for row in rows)
    assert "a4-before" in json.dumps(rows[0])
    assert "phone-before" in json.dumps(rows[1])


def test_geometry_shift_is_separate_from_item_change() -> None:
    before = signature(bundle())
    after_doc = copy.deepcopy(bundle())
    after_doc["frames"][0]["plan"]["pages"][0]["primitives"][0]["x_px"] += 3
    after = signature(after_doc)

    assert "geometry_shift" in row_codes(diff_signatures(before, after))
