"""Falsifiers for the perf gate's byte pins (scripts/check_perf.py + check_perf_rules.py)."""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

import check_perf  # noqa: E402  # pyrefly: ignore[missing-import]

POOL = "a" * 64
TODAY = date(2026, 12, 17)


def pin_doc(**overrides: object) -> dict:
    doc: dict = {
        "pool_sha": POOL,
        "profile": "laptop-shared",
        "tolerance": 1.5,
        "journeys": {},
        "p95": {"compose_p95_ms": 70000.0},
        "rss_mb": {
            "compose_per_frame_a4_mb": 300.0,
            "compose_per_frame_phone_mb": 310.0,
        },
        "bytes": {},
        "family_share_pct": {},
    }
    doc.update(overrides)
    return doc


def measured_doc(**overrides: object) -> dict:
    doc: dict = {
        "pool_sha": POOL,
        "profile": "laptop-shared",
        "workers": 2,
        "n": 5,
        "journeys": {},
        "p95": {"compose_p95_ms": 70000.0},
        "rss_mb": {
            "compose_per_frame_a4_mb": 300.0,
            "compose_per_frame_phone_mb": 310.0,
        },
        "bytes": {},
        "family_share_pct": {},
        "families": {},
        "bench": {"compose_p50_ms": 50000.0},
    }
    doc.update(overrides)
    return doc


def wire(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    measured: dict,
    pin: dict,
    raises: dict | None = None,
) -> tuple[Path, Path, Path]:
    pin_file = tmp_path / "perf_baseline.json"
    measured_file = tmp_path / "eval.json"
    raises_file = tmp_path / "perf_raise_reasons.json"
    pin_file.write_text(json.dumps(pin), encoding="utf-8")
    measured_file.write_text(json.dumps(measured), encoding="utf-8")
    if raises is not None:
        raises_file.write_text(json.dumps(raises), encoding="utf-8")
    monkeypatch.setattr(check_perf, "PIN", pin_file)
    monkeypatch.setattr(check_perf, "MEASURED", measured_file)
    monkeypatch.setattr(check_perf, "RAISES", raises_file)
    monkeypatch.setattr(check_perf, "_today", lambda: TODAY)
    return pin_file, measured_file, raises_file


def test_bytes_within_tolerance_is_green_and_above_reds_naming_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc(bytes={"open_edition_plan_gzip_bytes": 4200.0})
    pin = pin_doc(bytes={"open_edition_plan_gzip_bytes": 4300.0})
    wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    assert check_perf.main([]) == 0
    measured["bytes"]["open_edition_plan_gzip_bytes"] = 9000.0
    wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "open_edition_plan_gzip_bytes" in out and "B >" in out


def test_pinned_bytes_missing_from_snapshot_is_not_measured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured.pop("bytes", None)
    pin = pin_doc(bytes={"open_edition_plan_gzip_bytes": 4300.0})
    wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    assert check_perf.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_write_lowers_bytes_and_refuses_a_bytes_raise_without_a_reason_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc(bytes={"open_edition_plan_gzip_bytes": 4100.0})
    pin = pin_doc(bytes={"open_edition_plan_gzip_bytes": 4300.0})
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    assert check_perf.main(["--write"]) == 0
    assert json.loads(pin_file.read_text())["bytes"]["open_edition_plan_gzip_bytes"] == 4100.0
    measured["bytes"]["open_edition_plan_gzip_bytes"] = 9999.0
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    before = pin_file.read_text()
    assert check_perf.main(["--write"]) == 1
    assert pin_file.read_text() == before
    assert "open_edition_plan_gzip_bytes" in capsys.readouterr().err


def test_write_allows_a_bytes_raise_with_an_unexpired_reason_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc(bytes={"open_edition_plan_gzip_bytes": 9999.0})
    pin = pin_doc(bytes={"open_edition_plan_gzip_bytes": 4300.0})
    pin_file, _, _ = wire(
        tmp_path,
        monkeypatch,
        measured=measured,
        pin=pin,
        raises={
            "open_edition_plan_gzip_bytes": {
                "reason": "plan grew with a new field",
                "owner": "owner",
                "expiry": "2026-12-30",
            }
        },
    )
    assert check_perf.main(["--write"]) == 0
    assert json.loads(pin_file.read_text())["bytes"]["open_edition_plan_gzip_bytes"] == 9999.0
