"""Reel and validator hit checks beyond the strict input-key tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cache_helpers as h  # pyrefly: ignore[missing-import]
from cached_bundle import read_valid_bundle


def test_previous_reel_output_cannot_answer_a_strict_read(tmp_path, monkeypatch):
    h.need_corpus()
    monkeypatch.setattr(h.compose_days, "load_style", h.refused_style)
    options = h.cache_options(tmp_path)
    lenient = h.cached_compose(h.DAY, strict=False, **options)
    out = tmp_path / "out"
    out.mkdir()
    h.write_bundle(out, lenient)
    h.write_state(out, lenient)
    records = []
    monkeypatch.setattr(h.reel, "ProcessPoolExecutor", h.inline_pool(records))
    with pytest.raises(h.FlowError):
        h.reel.reuse_or_compose(
            [h.DAY],
            out=out,
            previous=out,
            corpus=h.REAL,
            measured=options["measured_dir"],
            engine_key="engine",
            style_hash="style",
            workers=1,
            cache_dir=options["cache_dir"],
            picture_cache=None,
            strict=True,
        )
    assert records and records[0][1]["strict"] is True


def test_pending_reel_worker_receives_lenient_strictness(tmp_path, monkeypatch):
    h.need_corpus()
    monkeypatch.setattr(h.compose_days, "load_style", h.refused_style)
    options = h.cache_options(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    records = []
    monkeypatch.setattr(h.reel, "ProcessPoolExecutor", h.inline_pool(records))
    results, _reused, _seconds = h.reel.reuse_or_compose(
        [h.DAY],
        out=out,
        previous=out,
        corpus=h.REAL,
        measured=options["measured_dir"],
        engine_key="engine",
        style_hash="style",
        workers=1,
        cache_dir=options["cache_dir"],
        picture_cache=None,
        strict=False,
    )
    assert records and records[0][1]["strict"] is False
    assert h.UNKNOWN_RULE_TONE in h.codes(results[h.DAY]["bundle"])
    assert (out / f"{h.DAY}.json").is_file()


def test_previous_reel_shortcut_requires_validated_pictures(tmp_path, monkeypatch):
    h.need_corpus()
    options = h.cache_options(tmp_path)
    out = tmp_path / "out"
    result = h.cached_compose(h.DAY, strict=True, **options)
    out.mkdir()
    h.write_bundle(out, result)
    h.write_state(out, result)
    records = []
    monkeypatch.setattr(h.reel, "ProcessPoolExecutor", h.inline_pool(records))
    h.reel.reuse_or_compose(
        [h.DAY],
        out=out,
        previous=out,
        corpus=h.REAL,
        measured=options["measured_dir"],
        engine_key="engine",
        style_hash="style",
        workers=1,
        cache_dir=options["cache_dir"],
        picture_cache=None,
        strict=True,
    )
    assert records, "the previous output was reused without validating picture availability"


def test_a_validated_hit_rejects_bad_entries_and_keeps_null_plan_refusals(tmp_path):
    h.need_corpus()
    options = h.cache_options(tmp_path)
    result = h.cached_compose(h.DAY, strict=True, **options)
    bundle = result["bundle"]
    good = h.write_entry(tmp_path / "good", h.DAY, bundle)
    assert read_valid_bundle(good, h.DAY, expected_frames=("a4", "phone")) is not None
    missing = tmp_path / "missing"
    missing.mkdir()
    assert read_valid_bundle(missing, h.DAY) is None

    truncated = h.write_entry(tmp_path / "truncated", h.DAY, bundle)
    path = truncated / f"{h.DAY}.json"
    path.write_text(path.read_text()[:-20])
    assert read_valid_bundle(truncated, h.DAY) is None

    malformed = h.write_entry(tmp_path / "malformed", h.DAY, bundle)
    (malformed / f"{h.DAY}.json").write_text("{broken")
    assert read_valid_bundle(malformed, h.DAY) is None

    wrong_schema = h.write_entry(tmp_path / "schema", h.DAY, {**bundle, "schema_version": "old"})
    assert read_valid_bundle(wrong_schema, h.DAY) is None

    duplicate = json.loads(json.dumps(bundle))
    duplicate["frames"][1]["frame"]["frame_id"] = duplicate["frames"][0]["frame"]["frame_id"]
    duplicate_entry = h.write_entry(tmp_path / "duplicate", h.DAY, duplicate)
    assert read_valid_bundle(duplicate_entry, h.DAY) is None

    frame_id = bundle["frames"][0]["frame"]["frame_id"]
    missing_frame = h.write_entry(tmp_path / "missing-frame", h.DAY, bundle)
    (missing_frame / f"{h.DAY}-{frame_id}.json").unlink()
    assert read_valid_bundle(missing_frame, h.DAY) is None

    bad_frame = h.write_entry(tmp_path / "bad-frame", h.DAY, bundle)
    (bad_frame / f"{h.DAY}-{frame_id}.json").write_text("{broken")
    assert read_valid_bundle(bad_frame, h.DAY) is None

    mismatch = h.write_entry(tmp_path / "mismatch", h.DAY, bundle)
    plan = json.loads((mismatch / f"{h.DAY}-{frame_id}.json").read_text())
    plan["edition_id"] = "another-day"
    (mismatch / f"{h.DAY}-{frame_id}.json").write_text(json.dumps(plan))
    assert read_valid_bundle(mismatch, h.DAY) is None

    trimmed = {**bundle, "frames": bundle["frames"][:1]}
    trimmed_entry = h.write_entry(tmp_path / "trimmed", h.DAY, trimmed)
    assert read_valid_bundle(trimmed_entry, h.DAY, expected_frames=("a4", "phone")) is None

    wrong_day = h.write_entry(tmp_path / "wrong-day", "day-2099-01-01", bundle)
    assert read_valid_bundle(wrong_day, "day-2099-01-01") is None

    refused = json.loads(json.dumps(bundle))
    refused["frames"][0]["plan"] = None
    refused["frames"][0]["refusal"] = "refused by test"
    refused_entry = h.write_entry(tmp_path / "refused", h.DAY, refused)
    (refused_entry / f"{h.DAY}-{frame_id}.json").unlink(missing_ok=True)
    assert read_valid_bundle(refused_entry, h.DAY) is not None
    refused["frames"][0]["refusal"] = None
    not_refused = h.write_entry(tmp_path / "not-refused", h.DAY, refused)
    assert read_valid_bundle(not_refused, h.DAY) is None
