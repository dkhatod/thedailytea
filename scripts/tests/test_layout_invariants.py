"""The layout-invariant harness: deterministic JSON, human summary, nonzero blockers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]
for _path in (str(SCRIPTS), str(SCRIPTS.parent), str(SCRIPTS.parent / "backend")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import layout_invariants  # noqa: E402  # pyrefly: ignore[missing-import]

from tests.curated_layout_invariants_fixtures import clean_scenarios  # noqa: E402


def test_the_fixture_gate_is_deterministic_and_passes_calibration(tmp_path: Path) -> None:
    out = tmp_path / "fixtures.json"
    code = layout_invariants.main(["--fixtures", "--commit", "test-sha", "--json-out", str(out)])
    assert code == 0
    first = json.loads(out.read_text())
    assert first["verdict"] == "pass"
    assert first["exit_code"] == 0
    assert first["commit"] == "test-sha"
    assert first["summary"]["blockers"] == 0
    assert first["scenarios"] and all(one["ok"] for one in first["scenarios"])
    second = tmp_path / "fixtures-two.json"
    assert (
        layout_invariants.main(["--fixtures", "--commit", "test-sha", "--json-out", str(second)])
        == 0
    )
    assert out.read_text() == second.read_text()


def test_fixture_findings_are_machine_json_with_codes_and_thresholds(tmp_path: Path) -> None:
    out = tmp_path / "fixtures.json"
    layout_invariants.main(["--fixtures", "--commit", "test-sha", "--json-out", str(out)])
    data = json.loads(out.read_text())
    witness = next(one for one in data["scenarios"] if one["name"] == "witness-gallery-floor")
    assert witness["expected"] == "gallery.cell_floor"
    finding = witness["findings"][0]
    assert set(finding) >= {"code", "page", "frame", "value", "threshold", "blocker", "params"}
    assert finding["blocker"] is True
    assert finding["threshold"] is not None


def test_offline_mode_composes_fixture_editions_and_reports_the_verdict(tmp_path: Path) -> None:
    out = tmp_path / "offline.json"
    code = layout_invariants.main(
        ["--offline", "--day", "days-quiet-rundown", "--commit", "test-sha", "--json-out", str(out)]
    )
    data = json.loads(out.read_text())
    assert data["mode"] == "offline"
    assert code == data["exit_code"]
    assert data["verdict"] in ("pass", "blocked")
    assert sorted({one["frame"] for one in data["frames"]}) == ["a4", "phone"]
    assert data["editions"][0]["edition"] == "days-quiet-rundown"
    for frame in data["frames"]:
        assert frame["measured"]
        assert frame["unmeasured"] == {}
    if data["summary"]["blockers"]:
        assert code == 1
        assert data["verdict"] == "blocked"


def test_bundle_mode_requires_both_declared_frames_and_passes_a_clean_bundle(
    tmp_path: Path,
) -> None:
    a4 = next(one for one in clean_scenarios() if one.name == "clean-item-0")
    phone = next(one for one in clean_scenarios() if one.name == "clean-phone-item")
    document = {
        "kind": "real",
        "date": "2026-12-30",
        "edition_id": "probe-bundle",
        "editorial": a4.world.editorial.model_dump(mode="json"),
        "items": {
            "a1": {"title": "Clean morning headline"},
            "r1": {"title": "Rundown row"},
        },
        "frames": [
            {
                "frame": {"frame_id": "a4"},
                "plan": a4.world.plan.model_dump(mode="json"),
                "report": {},
            },
            {
                "frame": {"frame_id": "phone"},
                "plan": phone.world.plan.model_dump(mode="json"),
                "report": {},
            },
        ],
    }
    full = tmp_path / "bundle-full.json"
    full.write_text(json.dumps(document))
    out = tmp_path / "bundle.json"
    code = layout_invariants.main(
        ["--bundle", str(full), "--commit", "test-sha", "--json-out", str(out)]
    )
    payload = json.loads(out.read_text())
    assert code == 0, payload
    assert payload["verdict"] == "pass"
    assert sorted(frame["frame"] for frame in payload["frames"]) == ["a4", "phone"]
    assert payload["summary"]["blockers"] == 0

    document["frames"] = document["frames"][:1]
    partial = tmp_path / "bundle-partial.json"
    partial.write_text(json.dumps(document))
    out2 = tmp_path / "bundle-partial-out.json"
    code2 = layout_invariants.main(
        ["--bundle", str(partial), "--commit", "test-sha", "--json-out", str(out2)]
    )
    payload2 = json.loads(out2.read_text())
    assert code2 == 1
    assert payload2["verdict"] == "blocked"
    assert any(one["code"] == "frames.parity" for one in payload2["frames"][-1]["findings"])


def test_unmeasured_input_is_exit_two_never_a_pass(tmp_path: Path) -> None:
    missing = tmp_path / "not-a-bundle.json"
    missing.write_text(json.dumps({"pages": []}))
    out = tmp_path / "bad.json"
    code = layout_invariants.main(
        ["--bundle", str(missing), "--commit", "test-sha", "--json-out", str(out)]
    )
    assert code == 2
    payload = json.loads(out.read_text())
    assert payload["verdict"] == "unmeasured"
    assert payload["exit_code"] == 2
    assert payload["error"]
