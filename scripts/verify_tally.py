"""The fast suite in one pass without `-x`: one line per test FILE, as each file ends.

`make verify-fast` stops at the first red test, so a red tree reports one failure and hides
the rest. This target runs the same pytest command **one process per test file**, several at
a time, and prints a file's line the moment its process ends: a slow or hanging file costs
its own line, never the whole report. Each run keeps its JUnit, so the evidence survives.

Under a red file's line it also prints each failure's *cause*: the test's name and pytest's
last message line, read from that file's JUnit. The same lines are written to
`.cache/verify-tally/causes.txt`, so a red tree can be bucketed into families without a
second `--tb=line` pass.

Usage: `make verify-tally` (optionally `JOBS=<n>`), or
`uv run python scripts/verify_tally.py --jobs 6`.
"""

from __future__ import annotations

import argparse
import ast
import os
import signal
import subprocess
import sys
import threading
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".cache" / "verify-tally"

#: The trees verify-fast's pytest runs. Keep this equal to the Makefile's list.
TREES = ("backend/tests", "harness/tests", "scripts/edition_reel/tests")

#: The verify-fast pytest flags, minus `-x`: the point is to keep going.
PYTEST_FLAGS = ("-q", "-m", "not slow", "-p", "no:randomly")

PRINT = threading.Lock()


def test_files() -> list[str]:
    """Every test module the fast gate runs, in a stable order."""
    found: list[str] = []
    for tree in TREES:
        found.extend(
            str(path.relative_to(ROOT)) for path in sorted((ROOT / tree).glob("test_*.py"))
        )
    return found


def run_command(command: Sequence[str], *, timeout: float) -> tuple[int, bool]:
    """Run one child in its own session; `(returncode, killed)`.

    A file that hangs must cost its own line, not the report: the child gets `timeout`
    seconds, and its whole process group is killed, because `uv run` is a wrapper and
    killing it alone leaves pytest working on (measured 1 Dec 2026: one cold file ran
    20 minutes past its parent's death and wrote no JUnit).
    """
    child = subprocess.Popen(  # noqa: S603 - a fixed command
        command, cwd=ROOT, start_new_session=True
    )
    try:
        return child.wait(timeout=timeout), False
    except subprocess.TimeoutExpired:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(child.pid, sig)
            except ProcessLookupError:
                break
            try:
                child.wait(timeout=5)
                break
            except subprocess.TimeoutExpired:
                continue
        return child.returncode if child.returncode is not None else -1, True


def run(one: str, index: int, *, timeout: float) -> tuple[Path, bool]:
    """Run one test file in its own process; `(junit, killed)`."""
    report = OUT / f"{index:03d}-{Path(one).stem}.xml"
    command = ["uv", "run", "pytest", one, *PYTEST_FLAGS, f"--junitxml={report}"]
    _, killed = run_command(command, timeout=timeout)
    return report, killed


def cause(case: ET.Element) -> str:
    """The one line that names a red: the test, and pytest's last message line."""
    for child in case:
        if child.tag in ("failure", "error"):
            text = (child.get("message") or child.text or "").strip().splitlines()
            last = text[-1].strip() if text else ""
            return f"{case.get('name')}: {last[:200]}"
    return str(case.get("name"))


#: One file's docstrings, parsed once per run: `{function_name: first docstring line}`.
_DOCSTRINGS: dict[str, dict[str, str]] = {}


def _docstrings(one: str) -> dict[str, str]:
    """Every test function's first docstring line in one file, plus `""` for the module."""
    cached = _DOCSTRINGS.get(one)
    if cached is not None:
        return cached
    found: dict[str, str] = {}
    try:
        tree = ast.parse((ROOT / one).read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        _DOCSTRINGS[one] = found
        return found
    module = ast.get_docstring(tree) or ""
    found[""] = first_line(module)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
            "test"
        ):
            found[node.name] = first_line(ast.get_docstring(node) or "")
    _DOCSTRINGS[one] = found
    return found


def first_line(text: str) -> str:
    """The first non-empty line of a docstring, as one line."""
    for line in text.splitlines():
        if line.strip():
            return " ".join(line.split())
    return ""


def premise(one: str, name: str) -> str:
    """The premise a red relied on: the test's own first docstring line, else the module's.

    A cause names *what* failed; a premise names the fixture state the assertion assumed, which
    is where most fixture rot hides ("entries aired in December", "a body of run-on words"). It
    costs one `ast` parse per red file and needs no change to the tests: the docstring is where
    a test already states its premise.
    """
    found = _docstrings(one)
    base = name.split("[", 1)[0]
    return found.get(base) or found.get("") or ""


def tally(report: Path) -> tuple[float, float, float, list[str]]:
    """`(passed, failed, seconds, causes)` from one JUnit file."""
    passed = failed = seconds = 0.0
    causes: list[str] = []
    if not report.is_file():
        return passed, failed, seconds, causes
    # Our own pytest wrote this file a moment ago; it is not untrusted input.
    for case in ET.parse(report).iter("testcase"):  # noqa: S314
        seconds += float(case.get("time") or 0.0)
        if any(child.tag in ("failure", "error") for child in case):
            failed += 1
            causes.append(cause(case))
        elif not any(child.tag == "skipped" for child in case):
            passed += 1
    return passed, failed, seconds, causes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=6, help="how many files run at once")
    parser.add_argument(
        "--timeout",
        type=float,
        default=600.0,
        help="seconds one file may run before its line says KILLED (default 600)",
    )
    args = parser.parse_args(argv)
    files = test_files()
    if not files:
        print("verify-tally: no test files found", file=sys.stderr)
        return 2
    run_id = datetime.now().strftime("%Y%m%dT%H%M%S")
    global OUT
    OUT = OUT / run_id
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT.parent / "latest").write_text(run_id + "\n", encoding="utf-8")
    totals = [0.0, 0.0, 0.0]
    killed: list[str] = []
    attributed: list[str] = []
    with ThreadPoolExecutor(max_workers=max(args.jobs, 1)) as pool:
        running = {
            pool.submit(run, one, index, timeout=args.timeout): one
            for index, one in enumerate(files)
        }
        for done in as_completed(running):
            one = running[done]
            report, died = done.result()
            passed, failed, seconds, causes = tally(report)
            with PRINT:
                line = f"{passed:5.0f} pass {failed:4.0f} fail {seconds:7.1f}s  {one}"
                if died:
                    line += f"  KILLED after {args.timeout:.0f}s"
                    killed.append(one)
                    attributed.append(f"{one}  KILLED after {args.timeout:.0f}s")
                print(line)
                for why in causes:
                    print(f"        {why}")
                    said = premise(one, why.split(":", 1)[0])[:200]
                    if said:
                        print(f"          premise: {said}")
                    attributed.append(f"{one}  {why}" + (f"  | premise: {said}" if said else ""))
                totals[0] += passed
                totals[1] += failed
                totals[2] += seconds
    (OUT / "causes.txt").write_text("\n".join(attributed) + "\n", encoding="utf-8")
    print(
        f"{totals[0]:5.0f} pass {totals[1]:4.0f} fail {totals[2]:7.1f}s  "
        f"TOTAL ({len(files)} files, {args.jobs} at a time, {len(killed)} killed); "
        f"junit + causes -> {OUT}"
    )
    return 0 if totals[1] == 0 and not killed else 1


if __name__ == "__main__":
    raise SystemExit(main())
