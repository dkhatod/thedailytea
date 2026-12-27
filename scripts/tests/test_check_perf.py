"""Falsifiers for the perf gate (`scripts/check_perf.py`, `make check-perf`).

The gate compares `harness/perf/eval.json` (measured snapshot) with `scripts/perf_baseline.json`
(pin) as JSON vs JSON. Every refusal is exercised on fixtures in a temp dir: a journey over the
pinned tolerance, a family share over its pin, a pool_sha mismatch, a missing/partial snapshot, a
family the bench marked `measured: false`, the raise door (refused, allowed, expired), and the
four mutations (drop the share check / drop the pool refusal / allow a raise without a row /
treat missing as 0) — each of those four must red a named test here.
"""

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
        "schema": "tdt.perf.baseline.v1",
        "owner": "owner",
        "why": "the test baseline",
        "command": "make eval --record",
        "commit": "abc123",
        "profile": "laptop-shared",
        "workers": 2,
        "n": 5,
        "pool_sha": POOL,
        "tolerance": 1.5,
        "tolerance_basis": "test basis",
        "tools": {"python": "3.13"},
        "machine": {"profile": "laptop-shared", "workers": 2},
        "journeys": {
            "warm_build_p50_ms": 60000.0,
            "compose_p50_ms": 50000.0,
            "grab_p50_ms": 15000.0,
            "cold_first_p50_ms": None,
        },
        "p95": {"compose_p95_ms": 70000.0},
        "rss_mb": {
            "compose_per_frame_a4_mb": 300.0,
            "compose_per_frame_phone_mb": 310.0,
        },
        "family_share_pct": {"compose.facts": 5.0, "compose.templates": 50.0},
    }
    doc.update(overrides)
    return doc


def measured_doc(**overrides: object) -> dict:
    doc: dict = {
        "schema": "tdt.eval.v1",
        "commit": "def456",
        "command": "make eval --record",
        "owner": "owner",
        "why": "the test baseline",
        "profile": "laptop-shared",
        "workers": 2,
        "cores": 18,
        "n": 5,
        "pool_sha": POOL,
        "tolerance": 1.5,
        "tolerance_basis": "test basis",
        "tools": {"python": "3.13"},
        "machine": {"profile": "laptop-shared", "workers": 2},
        "journeys": {
            "warm_build_p50_ms": 60000.0,
            "compose_p50_ms": 50000.0,
            "grab_p50_ms": 15000.0,
            "cold_first_p50_ms": None,
        },
        "p95": {"compose_p95_ms": 70000.0},
        "rss_mb": {
            "compose_per_frame_a4_mb": 300.0,
            "compose_per_frame_phone_mb": 310.0,
        },
        "family_share_pct": {"compose.facts": 5.0, "compose.templates": 50.0},
        "families": {
            "compose.facts": {"measured": True, "n": 5, "median_ms": 2500.0, "share_pct": 5.0},
            "compose.templates": {
                "measured": True,
                "n": 5,
                "median_ms": 25000.0,
                "share_pct": 50.0,
            },
        },
        "bench": {"schema": "tdt.bench.v2", "n": 5, "compose_p50_ms": 50000.0},
        "rows": [],
    }
    doc.update(overrides)
    return doc


def wire(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    measured: dict | None = None,
    pin: dict | None = None,
    raises: dict | None = None,
) -> tuple[Path, Path, Path]:
    pin_file = tmp_path / "perf_baseline.json"
    measured_file = tmp_path / "eval.json"
    raises_file = tmp_path / "perf_raise_reasons.json"
    if pin is not None:
        pin_file.write_text(json.dumps(pin), encoding="utf-8")
    if measured is not None:
        measured_file.write_text(json.dumps(measured), encoding="utf-8")
    if raises is not None:
        raises_file.write_text(json.dumps(raises), encoding="utf-8")
    monkeypatch.setattr(check_perf, "PIN", pin_file)
    monkeypatch.setattr(check_perf, "MEASURED", measured_file)
    monkeypatch.setattr(check_perf, "RAISES", raises_file)
    monkeypatch.setattr(check_perf, "_today", lambda: TODAY)
    return pin_file, measured_file, raises_file


def test_the_pin_at_the_measured_values_is_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wire(tmp_path, monkeypatch, measured=measured_doc(), pin=pin_doc())
    assert check_perf.main([]) == 0
    out = capsys.readouterr().out
    assert "perf: snapshot-pin" in out
    assert "not a live measurement" in out
    assert "perf: green" not in out


def test_journey_p50_within_tolerance_is_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["journeys"]["compose_p50_ms"] = 74000.0  # pin 50 000 x 1.5 = 75 000
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 0
    assert "snapshot-pin" in capsys.readouterr().out


def test_journey_p50_above_pin_times_tolerance_reds_naming_the_numbers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["journeys"]["compose_p50_ms"] = 76000.0
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "perf: RED" in out
    assert "compose_p50_ms" in out
    assert "76000" in out and "50000" in out and "1.50" in out and "75000" in out


def test_family_share_above_pin_reds_naming_the_family(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["family_share_pct"]["compose.templates"] = 50.1
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "perf: RED" in out
    assert "compose.templates" in out
    assert "50.1" in out and "50.0" in out


def test_pool_sha_mismatch_not_comparable_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc(pool_sha="b" * 64)
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT COMPARABLE" in out
    assert "pool_sha" in out


def test_missing_measured_snapshot_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wire(tmp_path, monkeypatch, measured=None, pin=pin_doc())
    assert check_perf.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_partial_bench_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured.pop("bench")
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_short_bench_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc(n=3)
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    assert "NOT MEASURED" in capsys.readouterr().out


def test_family_measured_false_says_not_measured_not_zero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["families"]["compose.templates"] = {
        "measured": False,
        "why": "no compose.templates span in any of 5 issues",
    }
    measured["family_share_pct"].pop("compose.templates")
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "compose.templates" in out
    assert "no compose.templates span" in out


def test_write_lowers_the_pin_and_copies_the_baseline_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["journeys"]["compose_p50_ms"] = 40000.0
    measured["family_share_pct"]["compose.templates"] = 48.0
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main(["--write"]) == 0
    written = json.loads(pin_file.read_text(encoding="utf-8"))
    assert written["journeys"]["compose_p50_ms"] == 40000.0
    assert written["family_share_pct"]["compose.templates"] == 48.0
    assert written["commit"] == "def456"
    assert "pin updated" in capsys.readouterr().out


def test_write_raise_refused_without_a_reason_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["journeys"]["compose_p50_ms"] = 60000.0
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    before = pin_file.read_text(encoding="utf-8")
    assert check_perf.main(["--write"]) == 1
    assert pin_file.read_text(encoding="utf-8") == before
    out = capsys.readouterr()
    assert "refused" in out.err
    assert "compose_p50_ms" in out.err


def test_write_raise_allowed_with_an_unexpired_reason_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["journeys"]["compose_p50_ms"] = 60000.0
    pin_file, _, _ = wire(
        tmp_path,
        monkeypatch,
        measured=measured,
        pin=pin_doc(),
        raises={
            "compose_p50_ms": {
                "reason": "known load regression tracked in perf-loop",
                "owner": "owner",
                "expiry": "2026-12-20",
            }
        },
    )
    assert check_perf.main(["--write"]) == 0
    written = json.loads(pin_file.read_text(encoding="utf-8"))
    assert written["journeys"]["compose_p50_ms"] == 60000.0
    assert "raised" in capsys.readouterr().out


def test_expired_raise_row_is_red_even_when_the_numbers_are_green(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wire(
        tmp_path,
        monkeypatch,
        measured=measured_doc(),
        pin=pin_doc(),
        raises={
            "compose_p50_ms": {
                "reason": "old waiver",
                "owner": "owner",
                "expiry": "2026-12-16",
            }
        },
    )
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "perf: RED" in out
    assert "expired" in out and "2026-12-16" in out


def test_write_refuses_with_an_expired_reason_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["journeys"]["compose_p50_ms"] = 60000.0
    pin_file, _, _ = wire(
        tmp_path,
        monkeypatch,
        measured=measured,
        pin=pin_doc(),
        raises={
            "compose_p50_ms": {
                "reason": "old waiver",
                "owner": "owner",
                "expiry": "2026-12-16",
            }
        },
    )
    before = pin_file.read_text(encoding="utf-8")
    assert check_perf.main(["--write"]) == 1
    assert pin_file.read_text(encoding="utf-8") == before


def test_write_bootstraps_a_missing_pin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured_doc(), pin=None)
    assert check_perf.main(["--write"]) == 0
    written = json.loads(pin_file.read_text(encoding="utf-8"))
    assert written["pool_sha"] == POOL
    assert written["journeys"]["compose_p50_ms"] == 50000.0
    assert written["tolerance"] == 1.5
    assert written["tolerance_basis"] == "test basis"


def test_write_requires_a_pool_sha_reason_row_to_rebaseline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc(pool_sha="c" * 64)
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    before = pin_file.read_text(encoding="utf-8")
    assert check_perf.main(["--write"]) == 2
    assert pin_file.read_text(encoding="utf-8") == before
    assert "NOT COMPARABLE" in capsys.readouterr().out


def test_missing_p95_section_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured.pop("p95")
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "p95" in out


def test_missing_p95_key_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["p95"].pop("compose_p95_ms")
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "compose_p95_ms" in out


def test_null_p95_pin_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pin = pin_doc(p95={"compose_p95_ms": None})
    wire(tmp_path, monkeypatch, measured=measured_doc(), pin=pin)
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "compose_p95_ms" in out


def test_missing_rss_key_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["rss_mb"].pop("compose_per_frame_a4_mb")
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "compose_per_frame_a4_mb" in out


def test_null_rss_pin_not_measured_exit_2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pin = pin_doc(rss_mb={"compose_per_frame_a4_mb": 300.0, "compose_per_frame_phone_mb": None})
    wire(tmp_path, monkeypatch, measured=measured_doc(), pin=pin)
    assert check_perf.main([]) == 2
    out = capsys.readouterr().out
    assert "NOT MEASURED" in out
    assert "compose_per_frame_phone_mb" in out


def test_p95_above_pin_times_tolerance_reds_naming_p95(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["p95"]["compose_p95_ms"] = 106000.0
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "perf: RED" in out
    assert "compose_p95_ms" in out
    assert "106000" in out and "70000" in out


def test_rss_above_350_target_reds_even_within_pin_tolerance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured["rss_mb"]["compose_per_frame_a4_mb"] = 360.0
    wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "perf: RED" in out
    assert "compose_per_frame_a4_mb" in out
    assert "350" in out


def test_rss_above_pin_tolerance_reds_naming_field(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pin = pin_doc(rss_mb={"compose_per_frame_a4_mb": 200.0, "compose_per_frame_phone_mb": 200.0})
    measured = measured_doc()
    measured["rss_mb"]["compose_per_frame_a4_mb"] = 301.0
    wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    assert check_perf.main([]) == 1
    out = capsys.readouterr().out
    assert "compose_per_frame_a4_mb" in out
    assert "301" in out and "200" in out


def test_write_fills_missing_p95_and_rss_pins(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pin = pin_doc(
        p95={"compose_p95_ms": None},
        rss_mb={"compose_per_frame_a4_mb": None, "compose_per_frame_phone_mb": None},
    )
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured_doc(), pin=pin)
    assert check_perf.main(["--write"]) == 0
    written = json.loads(pin_file.read_text(encoding="utf-8"))
    assert written["p95"]["compose_p95_ms"] == 70000.0
    assert written["rss_mb"]["compose_per_frame_a4_mb"] == 300.0
    assert written["rss_mb"]["compose_per_frame_phone_mb"] == 310.0
    assert "pin updated" in capsys.readouterr().out


def test_write_refuses_p95_raise_without_a_reason_row(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    pin = pin_doc(p95={"compose_p95_ms": 60000.0})
    measured = measured_doc()
    measured["p95"]["compose_p95_ms"] = 70000.0
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin)
    before = pin_file.read_text(encoding="utf-8")
    assert check_perf.main(["--write"]) == 1
    assert pin_file.read_text(encoding="utf-8") == before
    out = capsys.readouterr()
    assert "refused" in out.err and "compose_p95_ms" in out.err


def test_write_refuses_missing_snapshot_p95(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    measured = measured_doc()
    measured.pop("rss_mb")
    pin_file, _, _ = wire(tmp_path, monkeypatch, measured=measured, pin=pin_doc())
    before = pin_file.read_text(encoding="utf-8")
    assert check_perf.main(["--write"]) == 2
    assert pin_file.read_text(encoding="utf-8") == before
    assert "NOT MEASURED" in capsys.readouterr().out


def test_perf_doc_owner_exists_and_makefile_cites_no_dead_playbook() -> None:
    root = Path(__file__).resolve().parents[2]
    makefile = (root / "Makefile").read_text(encoding="utf-8")
    assert "docs/harness/PERF.md" not in makefile
    doc = (root / "docs" / "tooling.md").read_text(encoding="utf-8")
    assert "Performance snapshot pin" in doc
    source = (root / "scripts" / "check_perf.py").read_text(encoding="utf-8")
    assert "snapshot pin" in source.lower()


def test_raise_reason_with_unknown_metric_is_red(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wire(
        tmp_path,
        monkeypatch,
        measured=measured_doc(),
        pin=pin_doc(),
        raises={"no_such_metric": {"reason": "stale", "owner": "owner", "expiry": "2026-12-30"}},
    )
    assert check_perf.main([]) == 1
    assert "unknown metric" in capsys.readouterr().out
