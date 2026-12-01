"""The fast suite in one pass without `-x`: every failure, one line per test file.

`make verify-fast` stops at the first red test, so a red tree reports one failure and
hides the rest. This target runs the same pytest command in file chunks, keeps one JUnit
file per chunk, and prints a tally per test file, so a lane sees the whole list in one run.

Usage: `make verify-tally` (optionally `CHUNKS=<n>`), or
`uv run python scripts/verify_tally.py --chunks 4`.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".cache" / "verify-tally"

#: The trees verify-fast's pytest runs. Keep this equal to the Makefile's list.
TREES = ("backend/tests", "harness/tests", "scripts/edition_reel/tests")

#: The verify-fast pytest flags, minus `-x`: the point is to keep going.
PYTEST_FLAGS = ("-q", "-m", "not slow", "-n", "auto", "--dist", "loadfile", "-p", "no:randomly")


def test_files() -> list[str]:
    """Every test module the fast gate runs, in a stable order."""
    found: list[str] = []
    for tree in TREES:
        found.extend(
            str(path.relative_to(ROOT)) for path in sorted((ROOT / tree).glob("test_*.py"))
        )
    return found


def chunks(items: Sequence[str], size: int) -> Iterable[Sequence[str]]:
    """Fixed-size slices, so one slow file cannot starve the rest of a chunk."""
    for start in range(0, len(items), size):
        yield items[start : start + size]


def run(chunk: Sequence[str], index: int) -> Path:
    """Run one chunk and return its JUnit file; a red chunk is a result, not a stop."""
    report = OUT / f"chunk-{index}.xml"
    command = [
        "uv",
        "run",
        "pytest",
        *chunk,
        *PYTEST_FLAGS,
        f"--junitxml={report}",
    ]
    subprocess.run(command, cwd=ROOT, check=False)  # noqa: S603 - a fixed command
    return report


def tally(report: Path) -> dict[str, list[float]]:
    """`path -> [passed, failed, seconds]`, read from one JUnit file."""
    counts: dict[str, list[float]] = {}
    if not report.is_file():
        return counts
    # Our own pytest wrote this file a moment ago; it is not untrusted input.
    for case in ET.parse(report).iter("testcase"):  # noqa: S314
        name = case.get("classname", "").replace(".", "/") + ".py"
        line = counts.setdefault(name, [0, 0, 0.0])
        line[2] += float(case.get("time") or 0.0)
        if any(child.tag in ("failure", "error") for child in case):
            line[1] += 1
        elif not any(child.tag == "skipped" for child in case):
            line[0] += 1
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=int, default=4, help="how many pytest runs")
    args = parser.parse_args(argv)
    files = test_files()
    if not files:
        print("verify-tally: no test files found", file=sys.stderr)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    size = -(-len(files) // max(args.chunks, 1))
    totals = [0, 0, 0.0]
    for index, chunk in enumerate(chunks(files, size)):
        for name, (passed, failed, seconds) in sorted(
            tally(run(chunk, index)).items(), key=lambda pair: -pair[1][2]
        ):
            print(f"{passed:5.0f} pass {failed:4.0f} fail {seconds:7.1f}s  {name}")
            totals[0] += passed
            totals[1] += failed
            totals[2] += seconds
    print(
        f"{totals[0]:5.0f} pass {totals[1]:4.0f} fail {totals[2]:7.1f}s  TOTAL ({len(files)} files)"
    )
    return 0 if totals[1] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
