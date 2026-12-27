"""The blind review's verdict is data: `scripts/review_verdict.py` refuses every non-landing.

The rule lives in `scripts/review_verdict.py`: a landing proceeds only with verdict `trustworthy` or
`trustworthy with the stated gap` AND `blockers: []`, and the follow-ups are printed ready to append
to `FOLLOWUPS.md`. `trustworthy with the stated gap` must record its gap (`could_not_check`
non-empty or a non-empty `gap` key), while plain `trustworthy` needs none. This file pins each
refusal by the CLI's real exit code and named reason: a blocker (1), a non-landable verdict (1),
an unstated gap (1), a malformed/missing-key/empty-field verdict file (1), a follow-up without
exactly one class marker `class: <name>` or `one-off: <why>` (1), a follow-up naming a class with
no row in `scripts/defect_classes.json` (1, CLASS WITHOUT A ROW), and an absent file (2, NOT
MEASURED). The happy path exits 0 and prints the follow-up row.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "review_verdict.py"
sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

REQUIRED = ("lane", "sha", "verdict", "blockers", "followups", "could_not_check")


def _run(*argv: str) -> proc.Ran:
    return proc.run([sys.executable, str(SCRIPT), *argv], cwd=ROOT, timeout=30)


def _verdict(**changes: Any) -> dict[str, Any]:
    data: dict[str, Any] = {
        "lane": "lane/example",
        "sha": "941748db6",
        "verdict": "trustworthy",
        "blockers": [],
        "followups": [
            {
                "finding": "the comment says 167 while the pin holds 168",
                "owner": "scripts owner",
                "reversal": "trivial (one comment line)",
                "one-off": "a single stale comment in one file",
            }
        ],
        "could_not_check": ["fresh-clone adoption proof"],
    }
    data.update(changes)
    return data


def _write(tmp_path: Path, data: dict[str, Any] | str) -> Path:
    path = tmp_path / "lane-example.json"
    raw = data if isinstance(data, str) else json.dumps(data)
    path.write_text(raw, encoding="utf-8")
    return path


@pytest.mark.parametrize("verdict", ["trustworthy", "trustworthy with the stated gap"])
def test_landable_verdict_with_no_blockers_exits_0_and_prints_the_followup_row(
    tmp_path: Path, verdict: str
) -> None:
    path = _write(tmp_path, _verdict(verdict=verdict))
    done = _run("--check", str(path))
    assert done.code == 0, f"stdout={done.stdout!r} stderr={done.stderr!r}"
    today = dt.date.today()
    stamp = f"{today.day} {today.strftime('%b')}"
    row = (
        f"| {stamp} | `lane/example` @ `941748db6` | the comment says 167 while the pin holds 168 "
        "| scripts owner | trivial (one comment line) |"
    )
    assert row in done.stdout
    assert verdict in done.stdout


def test_not_yet_worth_reading_is_not_landable(tmp_path: Path) -> None:
    path = _write(tmp_path, _verdict(verdict="not yet worth reading"))
    done = _run("--check", str(path))
    assert done.code == 1
    assert "NOT LANDABLE: verdict not yet worth reading" in done.stderr


def test_an_invented_verdict_is_a_bad_verdict_file(tmp_path: Path) -> None:
    path = _write(tmp_path, _verdict(verdict="looks good"))
    done = _run("--check", str(path))
    assert done.code == 1
    assert "BAD VERDICT FILE: unknown verdict: looks good" in done.stderr


def test_a_nonempty_blocker_reopens_the_lane(tmp_path: Path) -> None:
    blocker = {"claim": "the test pins the new script", "command": "pytest -q", "exit": 1}
    path = _write(tmp_path, _verdict(blockers=[blocker]))
    done = _run("--check", str(path))
    assert done.code == 1
    assert "BLOCKED: blockers non-empty:" in done.stderr
    assert "the test pins the new script" in done.stderr


@pytest.mark.parametrize("key", REQUIRED)
def test_a_missing_required_key_is_a_bad_verdict_file(tmp_path: Path, key: str) -> None:
    data = _verdict()
    del data[key]
    path = _write(tmp_path, data)
    done = _run("--check", str(path))
    assert done.code == 1
    assert f"BAD VERDICT FILE: missing key {key}" in done.stderr


@pytest.mark.parametrize("key", ["lane", "sha"])
def test_an_empty_lane_or_sha_is_a_bad_verdict_file(tmp_path: Path, key: str) -> None:
    path = _write(tmp_path, _verdict(**{key: "   "}))
    done = _run("--check", str(path))
    assert done.code == 1
    assert f"BAD VERDICT FILE: empty {key}" in done.stderr


def test_invalid_json_is_a_bad_verdict_file(tmp_path: Path) -> None:
    path = _write(tmp_path, "{not json")
    done = _run("--check", str(path))
    assert done.code == 1
    assert "BAD VERDICT FILE: invalid JSON" in done.stderr


def test_an_absent_verdict_file_is_not_measured(tmp_path: Path) -> None:
    path = tmp_path / "absent.json"
    done = _run("--check", str(path))
    assert done.code == 2
    assert "NOT MEASURED" in done.stderr
    assert str(path) in done.stderr


def test_followups_mode_prints_only_the_rows(tmp_path: Path) -> None:
    path = _write(tmp_path, _verdict())
    done = _run("--followups", str(path))
    assert done.code == 0, done.stderr
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    assert len(lines) == 1
    assert lines[0].startswith("| ")
    assert "the comment says 167 while the pin holds 168" in lines[0]


@pytest.mark.parametrize("gap_field", [{}, {"gap": "   "}])
def test_trustworthy_with_the_stated_gap_refuses_when_no_gap_is_recorded(
    tmp_path: Path, gap_field: dict[str, str]
) -> None:
    data = _verdict(verdict="trustworthy with the stated gap", could_not_check=[], **gap_field)
    path = _write(tmp_path, data)
    done = _run("--check", str(path))
    assert done.code == 1
    assert "UNSTATED GAP: verdict trustworthy with the stated gap" in done.stderr
    assert "could_not_check or gap" in done.stderr


def test_plain_trustworthy_needs_no_gap(tmp_path: Path) -> None:
    path = _write(tmp_path, _verdict(verdict="trustworthy", could_not_check=[]))
    done = _run("--check", str(path))
    assert done.code == 0, f"stdout={done.stdout!r} stderr={done.stderr!r}"


def test_the_gap_key_records_the_stated_gap(tmp_path: Path) -> None:
    data = _verdict(
        verdict="trustworthy with the stated gap",
        could_not_check=[],
        gap="fresh-clone adoption proof not run",
    )
    path = _write(tmp_path, data)
    done = _run("--check", str(path))
    assert done.code == 0, f"stdout={done.stdout!r} stderr={done.stderr!r}"


def test_a_one_off_followup_exits_0(tmp_path: Path) -> None:
    path = _write(tmp_path, _verdict())
    done = _run("--check", str(path))
    assert done.code == 0, f"stdout={done.stdout!r} stderr={done.stderr!r}"


def test_a_followup_naming_a_class_with_a_row_exits_0(tmp_path: Path) -> None:
    followup = {
        "finding": "a queue built without the cost signal wrote null rows",
        "owner": "taxonomy owner",
        "reversal": "revert the guard row",
        "class": "cost-signal-lost",
    }
    path = _write(tmp_path, _verdict(followups=[followup]))
    done = _run("--check", str(path))
    assert done.code == 0, f"stdout={done.stdout!r} stderr={done.stderr!r}"


def test_a_followup_naming_a_class_without_a_row_reds(tmp_path: Path) -> None:
    followup = {
        "finding": "a failure no gate names",
        "owner": "scripts owner",
        "reversal": "add the row",
        "class": "a-class-nobody-filed",
    }
    path = _write(tmp_path, _verdict(followups=[followup]))
    done = _run("--check", str(path))
    assert done.code == 1
    assert "CLASS WITHOUT A ROW: followup 0 names class a-class-nobody-filed" in done.stderr


@pytest.mark.parametrize("marker", [{}, {"class": "cost-signal-lost", "one-off": "why"}])
def test_a_followup_without_exactly_one_class_marker_reds(
    tmp_path: Path, marker: dict[str, str]
) -> None:
    followup = {"finding": "f", "owner": "o", "reversal": "r", **marker}
    path = _write(tmp_path, _verdict(followups=[followup]))
    done = _run("--check", str(path))
    assert done.code == 1
    assert "followup 0 needs exactly one of class or one-off" in done.stderr


@pytest.mark.parametrize("marker", ["class", "one-off"])
def test_an_empty_class_marker_reds(tmp_path: Path, marker: str) -> None:
    followup = {"finding": "f", "owner": "o", "reversal": "r", marker: "   "}
    path = _write(tmp_path, _verdict(followups=[followup]))
    done = _run("--check", str(path))
    assert done.code == 1
    assert f"followup 0 empty {marker}" in done.stderr
