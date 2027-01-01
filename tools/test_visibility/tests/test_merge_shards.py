"""merge_shards: merged JUnit XML + fail-closed manifest + explicit not-run rows."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.test_visibility import merge_shards, native  # noqa: E402


def _case(file: str, name: str, *, failed: bool = False) -> str:
    classname = file.removesuffix(".py").replace("/", ".")
    failure = '<failure message="boom">boom</failure>' if failed else ""
    return (
        f'<testcase classname="{classname}" name="{name}" file="{file}" time="0">'
        f"{failure}</testcase>"
    )


def _write_run(visibility: Path, run: str, cases: list[tuple[str, str, bool]]) -> None:
    failures = sum(1 for _, _, failed in cases if failed)
    body = "".join(_case(file, name, failed=failed) for file, name, failed in cases)
    attrs = f'tests="{len(cases)}" failures="{failures}" errors="0" skipped="0"'
    xml = f'<testsuite name="pytest" {attrs}>{body}</testsuite>'
    native_dir = visibility / "runs" / run / "native"
    native_dir.mkdir(parents=True)
    (native_dir / "pytest.xml").write_text(xml, encoding="utf-8")


def _plan(tmp_path: Path, shards: list[dict]) -> Path:
    path = tmp_path / "plan.json"
    path.write_text(
        json.dumps({"schema": 1, "mode": "selected", "shards": shards}), encoding="utf-8"
    )
    return path


def _shard_meta(tmp_path: Path, index: int, run: str, *, rc: int = 0) -> None:
    directory = tmp_path / "shards"
    directory.mkdir(exist_ok=True)
    (directory / f"shard-{index}.json").write_text(
        json.dumps({"index": index, "run": run, "rc": rc, "wall_s": 2.0}), encoding="utf-8"
    )


def test_missing_and_cancelled_shards_never_turn_green(tmp_path: Path) -> None:
    visibility = tmp_path / "visibility"
    _write_run(visibility, "run0", [("a.py", "test_a", False)])
    _write_run(visibility, "run1", [("b.py", "test_b", True)])
    _shard_meta(tmp_path, 0, "run0")
    _shard_meta(tmp_path, 1, "run1", rc=1)
    _shard_meta(tmp_path, 2, "run-cancelled")
    plan = _plan(
        tmp_path,
        [
            {"index": 0, "files": ["a.py"]},
            {"index": 1, "files": ["b.py"]},
            {"index": 2, "files": ["c.py", "d.py"]},
        ],
    )
    out = tmp_path / "visibility" / "merged-pytest.xml"
    code = merge_shards.main(
        [
            "--plan",
            str(plan),
            "--visibility",
            str(visibility),
            "--shards",
            str(tmp_path / "shards"),
            "--out",
            str(out),
        ]
    )
    assert code == 0
    manifest = json.loads((out.parent / "merge-manifest.json").read_text(encoding="utf-8"))
    assert [row["status"] for row in manifest["shards"]] == ["ok", "failed", "missing"]
    assert manifest["not_run_files"] == ["c.py", "d.py"]
    assert manifest["missing_shards"] == [2]
    report = native.parse_junit(out)
    assert report.valid
    assert report.failures + report.errors >= 3
    failed_files = {case.file for case in report.cases if case.outcome == "failed"}
    assert {"b.py", "c.py", "d.py"} <= failed_files, failed_files
    assert manifest["counts"]["not_run"] == 2


def test_all_present_shards_count_sum_equals_baseline(tmp_path: Path) -> None:
    visibility = tmp_path / "visibility"
    cases = {
        "run0": [("a.py", "test_a1", False), ("a.py", "test_a2", False)],
        "run1": [("b.py", "test_b1", False), ("b.py", "test_b2", False)],
        "run2": [("c.py", "test_c1", False)],
    }
    for run, rows in cases.items():
        _write_run(visibility, run, rows)
    for index, run in enumerate(cases):
        _shard_meta(tmp_path, index, run)
    plan = _plan(
        tmp_path,
        [{"index": i, "files": [rows[0][0]]} for i, rows in enumerate(cases.values())],
    )
    out = tmp_path / "merged-pytest.xml"
    assert (
        merge_shards.main(
            [
                "--plan",
                str(plan),
                "--visibility",
                str(visibility),
                "--shards",
                str(tmp_path / "shards"),
                "--out",
                str(out),
            ]
        )
        == 0
    )
    manifest = json.loads((out.parent / "merge-manifest.json").read_text(encoding="utf-8"))
    assert manifest["not_run_files"] == [] and manifest["duplicate_files"] == []
    assert manifest["reported_files"] == ["a.py", "b.py", "c.py"]
    assert manifest["counts"]["tests"] == 5 and manifest["counts"]["passed"] == 5
    report = native.parse_junit(out)
    assert report.valid and report.tests == 5 and report.failures == 0


def test_count_sum_equals_sum_of_shard_rows_including_not_run(tmp_path: Path) -> None:
    visibility = tmp_path / "visibility"
    _write_run(
        visibility,
        "run0",
        [("a.py", "test_a1", False), ("a.py", "test_a2", False)],
    )
    _write_run(visibility, "run1", [("b.py", "test_b1", True), ("b.py", "test_b2", False)])
    _shard_meta(tmp_path, 0, "run0")
    _shard_meta(tmp_path, 1, "run1", rc=1)
    plan = _plan(
        tmp_path,
        [
            {"index": 0, "files": ["a.py"]},
            {"index": 1, "files": ["b.py"]},
            {"index": 2, "files": ["c.py"]},
        ],
    )
    out = tmp_path / "merged.xml"
    assert (
        merge_shards.main(
            [
                "--plan",
                str(plan),
                "--visibility",
                str(visibility),
                "--shards",
                str(tmp_path / "shards"),
                "--out",
                str(out),
            ]
        )
        == 0
    )
    manifest = json.loads((out.parent / "merge-manifest.json").read_text(encoding="utf-8"))
    for key in merge_shards.COUNT_KEYS:
        assert manifest["counts"][key] == sum(row["counts"][key] for row in manifest["shards"])
    assert manifest["counts"]["tests"] == 5
    assert manifest["counts"]["passed"] == 3
    assert manifest["counts"]["failed"] == 2
    assert manifest["counts"]["not_run"] == 1


def test_corrupt_plan_and_unreadable_report_exit_nonzero(tmp_path: Path) -> None:
    bad_plan = tmp_path / "bad.json"
    bad_plan.write_text("{not json", encoding="utf-8")
    assert (
        merge_shards.main(
            [
                "--plan",
                str(bad_plan),
                "--visibility",
                str(tmp_path / "v"),
                "--shards",
                str(tmp_path / "s"),
                "--out",
                str(tmp_path / "out.xml"),
            ]
        )
        == 2
    )
    visibility = tmp_path / "visibility"
    bad_dir = visibility / "runs" / "run1" / "native"
    bad_dir.mkdir(parents=True)
    (bad_dir / "pytest.xml").write_text("<not-junit>", encoding="utf-8")
    _shard_meta(tmp_path, 0, "run1")
    plan = _plan(tmp_path, [{"index": 0, "files": ["a.py"]}])
    out = tmp_path / "merged.xml"
    assert (
        merge_shards.main(
            [
                "--plan",
                str(plan),
                "--visibility",
                str(visibility),
                "--shards",
                str(tmp_path / "shards"),
                "--out",
                str(out),
            ]
        )
        == 1
    )
    manifest = json.loads((out.parent / "merge-manifest.json").read_text(encoding="utf-8"))
    assert manifest["shards"][0]["status"] == "unreadable"
    assert manifest["not_run_files"] == ["a.py"]
    report = native.parse_junit(out)
    assert report.valid and report.failures + report.errors == 1
