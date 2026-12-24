"""Run a wide explicit pytest selection in memory-bounded batches under one observation.

A single xdist worker keeps its interpreter and fixtures across every file it runs, so a
whole-branch selection of 150-300 files accumulates memory until the guard kills it. Wide
explicit selections are partitioned into batches (bounded by file count and recorded memory
peaks), each batch runs as its own pytest process with the caller's flags, and the child
results are merged into one count file and one JUnit report so the observer still records a
single run with per-test rows.

A selection that is not wide, not an explicit list of existing test files, or asks pytest for
fail-fast/collection-only modes runs in-process unchanged.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
for _path in (str(REPO), str(REPO / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]

BATCH_ENV = "TDTOBS_PYTEST_BATCH"
MAX_BATCH_FILES = 72
WIDE_FROM_FILES = 64
UNKNOWN_PEAK_MB = 300
TARGET_PEAK_MB = 3000
BASELINE_MB = 230

VALUE_FLAGS = frozenset(
    {
        "-k",
        "-m",
        "-p",
        "--plugin",
        "-n",
        "--numprocesses",
        "--dist",
        "--deselect",
        "-c",
        "-o",
        "--override-ini",
        "-W",
        "-r",
        "--tb",
        "--rootdir",
        "--basetemp",
        "--import-mode",
        "--log-level",
        "--log-cli-level",
        "--maxfail",
        "--timeout",
        "--durations",
        "--durations-min",
        "--max-worker-restart",
        "--tx",
        "--rsyncdir",
        "--rsyncignore",
        "--confcutdir",
        "--ignore",
        "--ignore-glob",
        "--junitxml",
    }
)
NO_BATCH_FLAGS = frozenset(
    {
        "-x",
        "--exitfirst",
        "--collect-only",
        "--co",
        "--lf",
        "--last-failed",
        "--ff",
        "--failed-first",
        "--stepwise",
        "--sw",
        "--cache-show",
        "--help",
        "-h",
        "--",
    }
)


def split_argv(argv: Sequence[str]) -> tuple[list[str], list[str], str | None]:
    """Split positional file arguments from flags, lifting the observer's JUnit target out."""
    files: list[str] = []
    flags: list[str] = []
    junit: str | None = None
    index = 0
    while index < len(argv):
        word = str(argv[index])
        if word.startswith("--junitxml="):
            junit = word.split("=", 1)[1]
            index += 1
            continue
        if word == "--junitxml" and index + 1 < len(argv):
            junit = str(argv[index + 1])
            index += 2
            continue
        if word.startswith("-"):
            flags.append(word)
            if "=" not in word and word in VALUE_FLAGS and index + 1 < len(argv):
                flags.append(str(argv[index + 1]))
                index += 1
            index += 1
            continue
        files.append(word)
        index += 1
    return files, flags, junit


def worker_width(flags: Sequence[str]) -> int:
    """The xdist width named by the flags, or 1 when unknown or automatic."""
    for index, word in enumerate(flags):
        value: str | None = None
        if word in ("-n", "--numprocesses") and index + 1 < len(flags):
            value = flags[index + 1]
        elif word.startswith("--numprocesses="):
            value = word.split("=", 1)[1]
        elif word.startswith("-n") and len(word) > 2:
            value = word[2:]
        if value is not None:
            try:
                return max(1, int(value))
            except ValueError:
                return 1
    return 1


def _recorded_peaks() -> dict[str, int]:
    try:
        import cost  # pyrefly: ignore[missing-import] - a sibling script

        history = cost.memory_history(cost.MEMORY)
    except Exception:
        return {}
    return {name: row.peak_mb for name, row in history.items() if row.peak_mb > 0}


def _estimate(peaks: dict[str, int], files: Sequence[str], width: int) -> int:
    values = [peaks.get(name) or UNKNOWN_PEAK_MB for name in files]
    total = sum(values)
    if not values:
        return 0
    spread = total - len(values) * BASELINE_MB
    ceiling = -(-spread // width) + BASELINE_MB if spread > 0 else max(values)
    return max(max(values), ceiling)


def batches(
    files: Sequence[str],
    flags: Sequence[str],
    peaks: dict[str, int] | None = None,
) -> list[list[str]]:
    """Partition wide explicit files into stable batches bounded by count and peak estimate."""
    if len(files) <= WIDE_FROM_FILES:
        return [list(files)]
    width = worker_width(flags)
    known = _recorded_peaks() if peaks is None else peaks
    out: list[list[str]] = []
    current: list[str] = []
    for name in files:
        candidate = [*current, name]
        if current and (
            len(candidate) > MAX_BATCH_FILES or _estimate(known, candidate, width) > TARGET_PEAK_MB
        ):
            out.append(current)
            current = [name]
        else:
            current = candidate
    if current:
        out.append(current)
    return out


def plan(argv: Sequence[str]) -> tuple[list[list[str]], list[str], str | None] | None:
    """The batch plan for an eligible wide selection, or None to run pytest unchanged."""
    files, flags, junit = split_argv(argv)
    if not files or len(files) <= WIDE_FROM_FILES:
        return None
    if any(word in NO_BATCH_FLAGS or word.startswith("--maxfail") for word in flags):
        return None
    if any("::" in name or not name.endswith(".py") or not Path(name).is_file() for name in files):
        return None
    parts = batches(files, flags)
    if len(parts) < 2:
        return None
    return parts, flags, junit


def exit_code(codes: Sequence[int]) -> int:
    """Aggregate child pytest exits: a real failure/interruption wins over no-test exits."""
    for code in codes:
        if code not in (0, 5):
            return code
    return 5 if codes and all(code == 5 for code in codes) else 0


def merge_counts(paths: Sequence[Path], target: Path, codes: Sequence[int]) -> None:
    """Sum each pytest bucket from the child count files; write nothing if any child missed."""
    if not paths or not all(path.is_file() for path in paths):
        return
    try:
        rows = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    except (OSError, ValueError):
        return
    sums = ("collected", "passed", "failed", "error", "skipped", "xfail", "deselected")
    total: dict[str, Any] = {key: sum(int(row.get(key, 0)) for row in rows) for key in sums}
    total["deselect_flags"] = max((int(row.get("deselect_flags", 0)) for row in rows), default=0)
    total["exit"] = exit_code(codes)
    try:
        target.write_text(json.dumps(total, sort_keys=True) + "\n", encoding="utf-8")
    except OSError:
        return


def merge_junit(paths: Sequence[Path], target: Path) -> None:
    """Merge per-batch pytest suites into the single native JUnit the observer binds."""
    suites: list[ET.Element] = []
    for path in paths:
        try:
            root = ET.parse(path).getroot()  # noqa: S314 - our own child report
        except (OSError, ET.ParseError):
            return
        if root.tag == "testsuite":
            suites.append(root)
        elif root.tag == "testsuites":
            suites.extend(root.iter("testsuite"))
        else:
            return
    if not suites:
        return
    merged = ET.Element("testsuites")
    for attr in ("tests", "failures", "errors", "skipped", "time"):
        values = [suite.attrib.get(attr) for suite in suites]
        if all(value is not None for value in values):
            if attr == "time":
                merged.set(attr, f"{sum(float(value or 0) for value in values):.3f}")
            else:
                merged.set(attr, str(sum(int(value or 0) for value in values)))
    for suite in suites:
        merged.append(suite)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        ET.ElementTree(merged).write(target, encoding="utf-8", xml_declaration=True)
    except OSError:
        return


def _direct(argv: Sequence[str], counts_cls: Callable[[], Any]) -> int:
    import pytest

    return int(pytest.main([str(word) for word in argv], plugins=[counts_cls()]))


def _run_batches(parts: Sequence[Sequence[str]], flags: Sequence[str], junit: str | None) -> int:
    runner = Path(__file__).with_name("pytest_counts.py")
    counts_target = os.environ.get("TDTOBS_PYTEST_COUNTS")
    codes: list[int] = []
    count_files: list[Path] = []
    junit_files: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="tdt-batches-") as tmp:
        work = Path(tmp)
        for index, part in enumerate(parts):
            env = dict(os.environ, **{BATCH_ENV: "1"})
            child = [sys.executable, str(runner), *part, *flags]
            if counts_target:
                count_file = work / f"counts-{index}.json"
                env["TDTOBS_PYTEST_COUNTS"] = str(count_file)
                count_files.append(count_file)
            if junit:
                report = work / f"junit-{index}.xml"
                child.append(f"--junitxml={report}")
                junit_files.append(report)
            log = work / f"log-{index}.txt"
            ran = proc.run(child, env=env, to_log=log)
            codes.append(ran.code)
            if log.is_file():
                with log.open(encoding="utf-8", errors="replace") as stream:
                    for chunk in iter(lambda: stream.read(65536), ""):
                        sys.stderr.write(chunk)
                sys.stderr.flush()
        if counts_target:
            merge_counts(count_files, Path(counts_target), codes)
        if junit:
            merge_junit(junit_files, Path(junit))
    return exit_code(codes)


def run(argv: Sequence[str], counts_cls: Callable[[], Any]) -> int:
    """Run pytest directly, or as memory-bounded batches when this is a wide explicit selection."""
    if os.environ.get(BATCH_ENV) == "1":
        return _direct(argv, counts_cls)
    planned = plan(argv)
    if planned is None:
        return _direct(argv, counts_cls)
    parts, flags, junit = planned
    return _run_batches(parts, flags, junit)
