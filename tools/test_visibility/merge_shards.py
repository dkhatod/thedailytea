"""Merge shard reports into one pytest XML and a fail-closed merge manifest.

The non-blocking telemetry CI job downloads the plan manifest, the shard manifests and every
shard's observed run dir, then runs this module. Each scheduled shard must report the files the
plan assigned it; a missing, cancelled or unreadable shard never turns green in merged evidence:
every unreported file gets an explicit NOT RUN error case in the merged XML and a manifest row.
The required backend aggregate gates shard job results directly; this module exits non-zero on
a corrupt plan, an unreadable report or a duplicated file (loud, non-blocking telemetry).
"""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.test_visibility import native  # noqa: E402  # pyrefly: ignore[missing-import]

COUNT_KEYS = ("tests", "passed", "failed", "errors", "skipped", "xfail", "not_run")


class PlanError(ValueError):
    """The plan manifest is missing or violates the shard partition contract."""


def _load_plan(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlanError(f"cannot read plan manifest {path}: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("shards"), list):
        raise PlanError("plan manifest must be an object with a shards list")
    seen: set[str] = set()
    expected: list[dict[str, Any]] = []
    for position, shard in enumerate(data["shards"]):
        if not isinstance(shard, dict):
            raise PlanError(f"plan shard at position {position} is not an object")
        index = shard.get("index")
        if not isinstance(index, int) or isinstance(index, bool):
            raise PlanError(f"plan shard {position} has no integer index")
        files = shard.get("files")
        if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
            raise PlanError(f"plan shard {index} files must be a list of paths")
        overlap = seen & set(files)
        if overlap:
            raise PlanError(f"plan duplicates file(s) across shards: {sorted(overlap)}")
        seen |= set(files)
        expected.append({"index": index, "files": files})
    data["expected"] = expected
    data["expected_files"] = sorted(seen)
    return data


def _manifests(directory: Path) -> dict[int, dict[str, Any]]:
    found: dict[int, dict[str, Any]] = {}
    if not directory.is_dir():
        return found
    for path in sorted(directory.glob("shard-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        index = data.get("index")
        if isinstance(index, int) and not isinstance(index, bool):
            found[index] = data
    return found


def _runs(visibility: Path) -> dict[str, dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    runs_dir = visibility / "runs"
    if not runs_dir.is_dir():
        return found
    for path in sorted(runs_dir.iterdir()):
        if not path.is_dir():
            continue
        xml_path = path / "native" / "pytest.xml"
        found[path.name] = {
            "run": path.name,
            "dir": path,
            "xml": xml_path,
            "has_xml": xml_path.is_file(),
        }
    return found


def _counts_from_report(report: native.NativeReport) -> dict[str, int]:
    return {
        "tests": report.tests,
        "passed": report.passed,
        "failed": report.failures + report.errors,
        "errors": report.errors,
        "skipped": report.skipped - report.xfail,
        "xfail": report.xfail,
        "not_run": 0,
    }


def _matches(case: native.NativeCase, file: str) -> bool:
    if case.file == file:
        return True
    if case.file is not None:
        return False
    module = file.removesuffix(".py").replace("/", ".")
    return case.key.partition("::")[0] == module or case.key.partition("::")[0].startswith(
        module + "."
    )


def _suites(root: ET.Element) -> list[ET.Element]:
    if root.tag == "testsuites":
        return list(root.iter("testsuite"))
    if root.tag == "testsuite":
        return [root]
    raise ValueError("JUnit root is neither testsuite nor testsuites")


def _not_run_suite(index: int, files: list[str], reason: str) -> ET.Element:
    suite = ET.Element(
        "testsuite",
        {
            "name": f"shard-{index}-not-run",
            "tests": str(len(files)),
            "failures": "0",
            "errors": str(len(files)),
            "skipped": "0",
        },
    )
    for file in files:
        classname = file.removesuffix(".py").replace("/", ".")
        case = ET.SubElement(
            suite,
            "testcase",
            {
                "classname": classname,
                "name": f"{file}::not_run",
                "file": file,
                "time": "0",
            },
        )
        error = ET.SubElement(case, "error", {"message": f"NOT RUN: {reason}"})
        error.text = f"{file} did not run: {reason}"
    return suite


def _assign_fallback(
    expected: list[dict[str, Any]],
    manifests: dict[int, dict[str, Any]],
    runs: dict[str, dict[str, Any]],
    mode: str,
) -> dict[int, str]:
    assigned: dict[int, str] = {}
    for shard in expected:
        meta = manifests.get(shard["index"]) or {}
        run_id = meta.get("run")
        if isinstance(run_id, str) and run_id:
            assigned[shard["index"]] = run_id
    unassigned = sorted(set(runs) - set(assigned.values()))
    single_unassigned = len(expected) == 1 and expected[0]["index"] not in assigned and unassigned
    if single_unassigned and (mode == "fallback" or len(unassigned) == 1):
        assigned[expected[0]["index"]] = unassigned[0]
    return assigned


def merge(
    plan: dict[str, Any],
    manifests: dict[int, dict[str, Any]],
    runs: dict[str, dict[str, Any]],
    *,
    out: Path,
) -> tuple[dict[str, Any], int]:
    """Build merged XML + manifest; returns (manifest, exit_code)."""
    expected = plan["expected"]
    mode = str(plan.get("mode") or "")
    assignment = _assign_fallback(expected, manifests, runs, mode)
    merged_root = ET.Element("testsuites", {"name": "tdt-merged"})
    shard_rows: list[dict[str, Any]] = []
    merged_reported_files: set[str] = set()
    duplicate_files: set[str] = set()
    not_run_files: list[str] = []
    total = dict.fromkeys(COUNT_KEYS, 0)
    exit_code = 0
    for shard in expected:
        index = shard["index"]
        expected_files = list(shard["files"])
        meta = manifests.get(index) or {}
        run_id = assignment.get(index)
        status = "missing"
        error = ""
        counts = dict.fromkeys(COUNT_KEYS, 0)
        reported_files: list[str] = []
        not_run_here: list[str] = list(expected_files)
        report: native.NativeReport | None = None
        report_root: ET.Element | None = None
        if run_id and run_id in runs and runs[run_id]["has_xml"]:
            xml_path = runs[run_id]["xml"]
            try:
                report = native.parse_junit(xml_path)
                if not report.valid:
                    raise ValueError("JUnit report is inconsistent")
                report_root = ET.parse(xml_path).getroot()  # noqa: S314 - local report
            except Exception as exc:
                status = "unreadable"
                error = f"{type(exc).__name__}: {exc}"
                report = None
                report_root = None
                exit_code = max(exit_code, 1)
        elif run_id and run_id in runs:
            status = "missing"
            error = "run dir has no native/pytest.xml"
        elif run_id:
            status = "missing"
            error = f"run {run_id} was not downloaded"
        else:
            error = "no shard manifest/run reported"
        if report is not None:
            counts = _counts_from_report(report)
            not_run_here = []
            for file in expected_files:
                if any(_matches(case, file) for case in report.cases):
                    reported_files.append(file)
                    if file in merged_reported_files:
                        duplicate_files.add(file)
                    merged_reported_files.add(file)
                else:
                    not_run_here.append(file)
            if report.failures or report.errors or int(meta.get("rc") or 0) not in (0,):
                status = "failed" if report.failures or report.errors else "unreadable"
                if status == "unreadable":
                    exit_code = max(exit_code, 1)
                    error = f"shard exited rc={meta.get('rc')} without a failed case"
            elif not_run_here:
                status = "incomplete"
            else:
                status = "ok"
            if report_root is not None:
                for suite in _suites(report_root):
                    if suite.attrib.get("name"):
                        suite.attrib["name"] = f"shard-{index}:{suite.attrib['name']}"
                    merged_root.append(suite)
            counts["not_run"] = len(not_run_here)
        if not_run_here:
            reason = f"shard {index} {status}" + (f" ({error})" if error else "")
            merged_root.append(_not_run_suite(index, not_run_here, reason))
            not_run_files.extend(not_run_here)
            counts["not_run"] = len(not_run_here)
            counts["errors"] += len(not_run_here)
            counts["failed"] += len(not_run_here)
            counts["tests"] += len(not_run_here)
        for key in COUNT_KEYS:
            total[key] += counts[key]
        shard_rows.append(
            {
                "index": index,
                "status": status,
                "run": run_id,
                "files": expected_files,
                "reported_files": reported_files,
                "not_run_files": not_run_here,
                "counts": counts,
                "wall_s": meta.get("wall_s"),
                "error": error,
            }
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(merged_root).write(out, encoding="utf-8", xml_declaration=True)
    if duplicate_files:
        exit_code = max(exit_code, 1)
    manifest = {
        "schema": 1,
        "mode": mode,
        "base": plan.get("base"),
        "shards": shard_rows,
        "expected_files": plan["expected_files"],
        "reported_files": sorted(merged_reported_files),
        "not_run_files": sorted(not_run_files),
        "duplicate_files": sorted(duplicate_files),
        "missing_shards": [row["index"] for row in shard_rows if row["status"] == "missing"],
        "counts": total,
        "merged_xml": str(out),
    }
    return manifest, exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge shard pytest XML reports and manifest")
    parser.add_argument("--plan", required=True)
    parser.add_argument("--visibility", required=True)
    parser.add_argument("--shards", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--manifest-out", default=None)
    args = parser.parse_args(argv)
    try:
        plan = _load_plan(Path(args.plan))
    except PlanError as exc:
        print(f"merge-shards: exit 2 — {exc}", file=sys.stderr)
        return 2
    visibility = Path(args.visibility)
    manifests = _manifests(Path(args.shards))
    runs = _runs(visibility)
    out = Path(args.out)
    manifest, code = merge(plan, manifests, runs, out=out)
    manifest_path = (
        Path(args.manifest_out) if args.manifest_out else out.parent / "merge-manifest.json"
    )
    manifest["merged_xml"] = str(out)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=True), encoding="utf-8")
    print(
        f"merge-shards: shards={len(manifest['shards'])} reported={len(manifest['reported_files'])}"
        f" not_run={len(manifest['not_run_files'])} duplicates={len(manifest['duplicate_files'])}"
        f" rc={code} -> {out}"
    )
    return code


if __name__ == "__main__":
    raise SystemExit(main())
