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
import queue
import sys
import tempfile
import threading
import uuid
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
MAX_BATCH_FILES = 24
WIDE_FROM_FILES = 64
UNKNOWN_PEAK_MB = 300
TARGET_PEAK_MB = 3000
BASELINE_MB = 230
HEAVY_SECONDS = 60.0
HEAVY_PEAK_MB = 1500
UNKNOWN_SECONDS = 20.0
TARGET_CHUNK_SECONDS = 30.0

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


def _profile_width() -> int | None:
    try:
        from harness.core.capacity_profile import load_profile

        return load_profile().width
    except Exception:
        return None


def worker_width(flags: Sequence[str]) -> int:
    """The bounded pool width named by the flags, or 1 when unknown or serial."""
    raw: str | None = None
    for index, word in enumerate(flags):
        if word in ("-n", "--numprocesses") and index + 1 < len(flags):
            raw = str(flags[index + 1])
        elif word.startswith("--numprocesses="):
            raw = word.split("=", 1)[1]
        elif word.startswith("-n") and len(word) > 2:
            raw = word[2:]
    if raw is None:
        return 1
    if raw in {"auto", "logical"}:
        return _profile_width() or 1
    try:
        width = max(1, int(raw))
    except ValueError:
        return 1
    limit = _profile_width()
    return min(width, limit) if limit else width


def _has_xdist(flags: Sequence[str]) -> bool:
    return any(
        word in ("-n", "--numprocesses")
        or word.startswith("--numprocesses=")
        or (word.startswith("-n") and len(word) > 2)
        for word in flags
    )


def strip_xdist(flags: Sequence[str]) -> list[str]:
    out: list[str] = []
    index = 0
    while index < len(flags):
        word = str(flags[index])
        if word in ("-n", "--numprocesses", "--dist", "--tx", "--max-worker-restart"):
            index += 2
            continue
        if word.startswith(("--numprocesses=", "--dist=", "--tx=", "--max-worker-restart=")) or (
            word.startswith("-n") and len(word) > 2
        ):
            index += 1
            continue
        out.append(word)
        index += 1
    return out


def _shared_path(name: str) -> Path | None:
    try:
        from tools.test_visibility.home import shared_checkout

        candidate = shared_checkout() / ".cache" / "tdt-visibility" / name
    except Exception:
        return None
    return candidate if candidate.is_file() else None


def _recorded_peaks() -> dict[str, int]:
    try:
        import cost  # pyrefly: ignore[missing-import] - a sibling script

        path = Path(cost.MEMORY)
        if not path.is_file():
            shared = _shared_path("memory.jsonl")
            if shared is not None:
                path = shared
        history = cost.memory_history(path)
    except Exception:
        return {}
    return {name: row.peak_mb for name, row in history.items() if row.peak_mb > 0}


def _recorded_durations() -> dict[str, float]:
    try:
        import cost  # pyrefly: ignore[missing-import] - a sibling script

        lake = Path(cost.LAKE)
        if not lake.is_file():
            shared = _shared_path("visibility.duckdb")
            if shared is None:
                return {}
            lake = shared
        history, _ = cost.lake_history(lake)
    except Exception:
        return {}
    return {name: row.ms for name, row in history.items() if row.ms > 0}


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
    durations: dict[str, float] | None = None,
) -> list[list[str]]:
    """Partition wide explicit files into chunks bounded by peak, duration, count and work."""
    if len(files) <= WIDE_FROM_FILES:
        return [list(files)]
    known = _recorded_peaks() if peaks is None else peaks
    times = _recorded_durations() if durations is None else durations
    out: list[list[str]] = []
    current: list[str] = []
    current_seconds = 0.0

    def flush() -> None:
        nonlocal current, current_seconds
        if current:
            out.append(current)
            current = []
            current_seconds = 0.0

    for name in files:
        peak = known.get(name, 0)
        seconds = float(times.get(name, 0.0))
        if peak >= HEAVY_PEAK_MB or seconds >= HEAVY_SECONDS:
            flush()
            out.append([name])
            continue
        candidate = [*current, name]
        candidate_seconds = current_seconds + seconds
        if current and (
            len(candidate) > MAX_BATCH_FILES
            or _estimate(known, candidate, 1) > TARGET_PEAK_MB
            or (seconds > 0 and candidate_seconds > TARGET_CHUNK_SECONDS)
        ):
            flush()
            current = [name]
            current_seconds = seconds
        else:
            current = candidate
            current_seconds = candidate_seconds
    flush()
    return out


def _part_seconds(part: Sequence[str], durations: dict[str, float]) -> float:
    return sum(float(durations.get(name, UNKNOWN_SECONDS)) for name in part)


def schedule(parts: Sequence[Sequence[str]], durations: dict[str, float]) -> list[list[str]]:
    """Order chunks longest-first so a bounded work queue keeps every worker busy."""
    return sorted(
        (list(part) for part in parts),
        key=lambda part: _part_seconds(part, durations),
        reverse=True,
    )


def estimate_seconds(
    parts: Sequence[Sequence[str]], durations: dict[str, float], *, width: int
) -> float:
    """Estimated wall seconds: longest-first queue across the bounded pool."""
    slots = [0.0] * max(1, int(width))
    for part in schedule(parts, durations):
        slot = min(range(len(slots)), key=lambda index: slots[index])
        slots[slot] += _part_seconds(part, durations)
    return round(max(slots) if slots else 0.0, 3)


def budget_line(
    parts: Sequence[Sequence[str]],
    durations: dict[str, float],
    *,
    width: int,
    timeout: int | None,
) -> str:
    estimate = estimate_seconds(parts, durations, width=width)
    horizon = f"{timeout} s" if timeout is not None else "unnamed timeout"
    return (
        f"budget: {len(parts)} chunk(s) on {width} worker(s), estimated {estimate:g} s of {horizon}"
    )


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
    width = worker_width(flags)
    child_flags = strip_xdist(flags)
    durations = _recorded_durations()
    ordered = schedule(parts, durations)
    timeout_raw = (
        os.environ.get("TDTOBS_BATCH_TIMEOUT") or os.environ.get("TDTOBS_TESTS_TIMEOUT") or ""
    ).strip()
    timeout = int(timeout_raw) if timeout_raw.isdigit() else None
    sys.stderr.write(budget_line(ordered, durations, width=width, timeout=timeout) + "\n")
    sys.stderr.flush()
    uid = os.environ.get("PYTEST_XDIST_TESTRUNUID") or uuid.uuid4().hex
    xdist = _has_xdist(flags)
    with tempfile.TemporaryDirectory(prefix="tdt-batches-") as tmp:
        work = Path(tmp)
        count_files = [work / f"counts-{index}.json" for index in range(len(ordered))]
        junit_files = [work / f"junit-{index}.xml" for index in range(len(ordered))]
        logs = [work / f"log-{index}.txt" for index in range(len(ordered))]
        codes = [1] * len(ordered)
        tasks: queue.Queue[tuple[int, list[str]]] = queue.Queue()
        for index, part in enumerate(ordered):
            tasks.put((index, part))

        def run_slot(slot: int) -> None:
            while True:
                try:
                    index, part = tasks.get_nowait()
                except queue.Empty:
                    return
                try:
                    env = dict(
                        os.environ,
                        **{BATCH_ENV: "1", "PYTEST_XDIST_TESTRUNUID": uid},
                    )
                    if xdist:
                        env["PYTEST_XDIST_WORKER"] = f"gw{slot}"
                    if counts_target:
                        env["TDTOBS_PYTEST_COUNTS"] = str(count_files[index])
                    else:
                        env.pop("TDTOBS_PYTEST_COUNTS", None)
                    child = [sys.executable, str(runner), *part, *child_flags]
                    if junit:
                        child.append(f"--junitxml={junit_files[index]}")
                    ran = proc.run(child, env=env, to_log=logs[index])
                    codes[index] = ran.code
                except Exception as exc:
                    codes[index] = 2
                    sys.stderr.write(f"batches: child {index} could not run: {exc}\n")
                finally:
                    tasks.task_done()

        threads = [
            threading.Thread(target=run_slot, args=(slot,), daemon=True)
            for slot in range(min(width, len(ordered)))
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        for log in logs:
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
