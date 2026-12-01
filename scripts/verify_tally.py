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
import subprocess
import sys
import threading
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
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


def run(one: str, index: int) -> Path:
    """Run one test file in its own process and return its JUnit file."""
    report = OUT / f"{index:03d}-{Path(one).stem}.xml"
    command = ["uv", "run", "pytest", one, *PYTEST_FLAGS, f"--junitxml={report}"]
    subprocess.run(command, cwd=ROOT, check=False)  # noqa: S603 - a fixed command
    return report


def cause(case: ET.Element) -> str:
    """The one line that names a red: the test, and pytest's last message line."""
    for child in case:
        if child.tag in ("failure", "error"):
            text = (child.get("message") or child.text or "").strip().splitlines()
            last = text[-1].strip() if text else ""
            return f"{case.get('name')}: {last[:200]}"
    return str(case.get("name"))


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
    args = parser.parse_args(argv)
    files = test_files()
    if not files:
        print("verify-tally: no test files found", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    totals = [0.0, 0.0, 0.0]
    attributed: list[str] = []
    with ThreadPoolExecutor(max_workers=max(args.jobs, 1)) as pool:
        running = {pool.submit(run, one, index): one for index, one in enumerate(files)}
        for done in as_completed(running):
            one = running[done]
            passed, failed, seconds, causes = tally(done.result())
            with PRINT:
                print(f"{passed:5.0f} pass {failed:4.0f} fail {seconds:7.1f}s  {one}")
                for why in causes:
                    print(f"        {why}")
                attributed.extend(f"{one}  {why}" for why in causes)
                totals[0] += passed
                totals[1] += failed
                totals[2] += seconds
    (OUT / "causes.txt").write_text("\n".join(attributed) + "\n", encoding="utf-8")
    print(
        f"{totals[0]:5.0f} pass {totals[1]:4.0f} fail {totals[2]:7.1f}s  "
        f"TOTAL ({len(files)} files, {args.jobs} at a time); "
        f"causes -> {OUT / 'causes.txt'}"
    )
    return 0 if totals[1] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
