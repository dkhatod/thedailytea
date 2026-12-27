"""`make tests`: one pytest selection under the guard, one line you can read, and a lake row.

The command this replaces, typed by three lanes tonight (measured 14 Dec):

    memguard.sh 8000 2400 uv run pytest <files> -q --deselect <one test> > /tmp/x.log 2>&1; \\
        grep -E "passed|failed" | tail -5

Five things were wrong with it, and each one has a home here:

* **the exit code** -- the pipeline's status is `tail`'s, so a red suite read green. This starts
  the child as a child and exits with its code, unchanged: pytest's 1 (tests failed) and 2
  (interrupted, e.g. a collection error), and the guard's 124 (timeout) / 137 (memory cap).
* **the counts** -- that grep does not match `error`, so a collection error printed nothing.
  The counts come from `scripts/pytest_counts.py`, which reads pytest's own buckets, and a run
  whose counts were never written says `counts not recorded` instead of printing zeros.
* **the reason** -- a `--deselect` with no `WHY=` is refused, and the refusal names the flag: a
  test skipped for an unrecorded reason is a suite that lies about what it checked.
* **the cap** -- priced from `scripts/cost.py`'s memory lake when the files have recorded peaks
  (`cap 4000 MB holds every recorded peak`), and said to be **guessed** when they do not, so
  nobody raises a limit to hide a kill.
* **the record** -- the run lands in the lake as a `receipt` run row (peak, seconds, command,
  exit, sha) even though it never went through `observe run`, because a suite run nobody can see
  is a run `make verdict` can only answer UNKNOWN about.

What a receipt is NOT: proof of *what* passed. It carries peak, seconds, command, exit and sha,
and **no per-test rows**, so `verdict` reads it as evidence that something ran, never as
executed-owner-test evidence. The `verify-changed` gate sets `TDTOBS_TESTS_OBSERVE=<stage>`:
the guarded pytest then runs through `observe run <stage>`, landing a test-bearing run with
`test_results` beside the receipt so its `selection_runs` row can join one; a bare `make tests`
stays receipt-only.

Time is the guard's clock: `scripts/memguard.sh` measures the seconds and the peak, samples RSS
every 0.5 s (so a very short run reports a peak of 0 MB) and its clock is whole seconds, which is
why the summary line prints `41 s` and not `41.2 s` -- one clock for the number the lake stores.

**The selected run is parallel at the profile clamp.** More than one selected file runs pytest
through xdist with the shared `land_check.worker_flags` (`-n 3` on `laptop-shared`, `-n 4` on
`laptop-solo`, logical cores on `ci`); one file stays serial. A 28-file selection that took 249.5 s
serially is the reason: the selection path was the last serial suite in the tree.

Usage:
    make tests FILES="a.py b.py" [WHY="…"] [TIMEOUT=600] [MEM=4000] [DESELECT="<nodeid>"]

Exit: the child's own, as above; 2 for a usage error (no FILES, or a deselect with no WHY).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Sequence
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import tests_reds  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core.capacity_profile import nproc  # noqa: E402  # pyrefly: ignore[missing-import]
from land_check import (  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
    SuiteConfigError,
    clamped_workers,
    worker_flags,
)
from tests_cap import cap_line  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from tests_record import (  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
    counts_of,
    fold_receipt,
    guard_of,
)

GUARD = REPO / "scripts" / "memguard.sh"
RUNNER = ("uv", "run", "python", "scripts/pytest_counts.py")
USAGE = (
    'usage: make tests FILES="a.py b.py" [WHY="…"] [TIMEOUT=600] [MEM=4000] [DESELECT="<nodeid>"]'
)
#: The one flag whose absence of a reason this tool refuses. Named in the refusal itself.
UNEXPLAINED = "--deselect"

#: Parallel starts at two selected files: one file is one process already and must not pay xdist's
#: worker spawn, and xdist's startup is measured against a two-file selection in the proof.
PARALLEL_FROM = 2

#: When `verify-changed` sets `TDTOBS_TESTS_OBSERVE=<stage>`, the guarded pytest runs through
#: `observe run <stage>` so the run carries per-test rows; a bare `make tests` stays receipt-only.
OBSERVE_ENV = "TDTOBS_TESTS_OBSERVE"
OBSERVE = ("uv", "run", "python", "tools/observe", "run")


def observed(argv: Sequence[str]) -> list[str]:
    """Wrap the pytest child in `observe run <stage>` when the gate asks for a test-bearing run."""
    stage = os.environ.get(OBSERVE_ENV, "").strip()
    return [*OBSERVE, stage, "--", *argv] if stage else list(argv)


def files_from(words: str) -> list[str]:
    """The selection, split on whitespace: the form `FILES="a.py b.py"` already has."""
    return words.split()


def refusal(files: Sequence[str], deselects: Sequence[str], why: str) -> str | None:
    """The usage sentence for a selection this tool will not run, or ``None``.

    Only two selections are refused, and both are refusals rather than warnings because the
    alternative is a run that looks like a measurement: an empty one proves nothing, and a
    `--deselect` with no reason is a test that stopped counting for a reason nobody wrote down.
    """
    if not files:
        return f"tests: no FILES, so there is nothing to run. {USAGE}"
    if deselects and not why.strip():
        return (
            f"tests: refusing {UNEXPLAINED} without WHY=. A test skipped for an unrecorded"
            ' reason is a suite that lies about what it checked; add WHY="<why, and a ticket>",'
            f" or drop the flag. {USAGE}"
        )
    return None


def child(
    files: Sequence[str], deselects: Sequence[str], args: str = "", *, width: str | None = None
) -> list[str]:
    """The canonical command: counts runner, the selection, `-q`, the worker flags, the deselects.

    `-q` is the lane's own habit (it keeps one line per failure instead of a header block), and
    nothing here changes what pytest decides -- `scripts/pytest_counts.py` only records it.

    A selection of two or more files runs in parallel at the profile clamp with the shared
    `land_check.worker_flags` (`-n 3` laptop-shared, `-n 4` laptop-solo, logical cores on `ci` --
    `width` defaults to `land_check.clamped_workers()`); a single file stays serial because xdist
    would only add worker startup to a run that is one process anyway.
    """
    argv = [*RUNNER, *files, "-q"]
    if len(files) >= PARALLEL_FROM:
        argv += list(worker_flags(clamped_workers() if width is None else width))
    for one in deselects:
        argv += [UNEXPLAINED, one]
    return [*argv, *args.split()]


def summary_line(
    counts: dict[str, int] | None,
    *,
    seconds: int | None,
    peak_mb: int | None,
    code: int,
    workers: str | None = None,
) -> str:
    """The one line: five counts, the guard's seconds and peak, and the child's exit.

    A count the runner never wrote is `counts not recorded`, never `0`: a zero that means
    "nothing was measured" is read as "nothing failed", which is the defect this file exists for.
    """
    if counts is None:
        head = "tests: counts not recorded (the runner wrote no summary)"
    else:
        head = (
            f"tests: {counts['passed']} passed, {counts['failed']} failed,"
            f" {counts['error']} error, {counts['deselected']} deselected,"
            f" {counts['skipped']} skipped"
        )
    took = "s not measured" if seconds is None else f"{seconds} s"
    peak = "peak not measured" if peak_mb is None else f"peak {peak_mb} MB"
    scale = f" · {workers}" if workers else ""
    return f"{head} · {took} · {peak}{scale} · exit {code}"


def ignored_deselect_line(deselects: Sequence[str], counts: dict[str, int] | None) -> str | None:
    """Name the `--deselect` flags pytest ignored, or ``None`` when every one of them landed.

    pytest matches a `--deselect` by node id and **silently ignores** one it cannot match, so a
    lane that passes a path outside the rootdir gets a run where the test it meant to skip ran
    (measured 14 Dec: two tests ran, both passed, and a flag-counter printed `1 deselected`).
    That is the fifth defect rebuilt inside the fix, so the effect is what the summary reports
    and this line is what makes the no-op visible. It does not change the exit code: more was
    tested than was asked for, and the runner's own code is still the answer.
    """
    if not deselects or counts is None:
        return None
    real = counts.get("deselected")
    if real is None or real >= len(deselects):
        return None
    missed = len(deselects) - real
    return (
        f"   {UNEXPLAINED} matched nothing: {len(deselects)} flag(s) asked, {missed} test(s) NOT"
        " deselected — pytest ignores a nodeid it cannot match, so those tests RAN."
        " Check the path against `uv run pytest --collect-only -q <files>`"
    )


def deselect_lines(deselects: Iterable[str], why: str) -> list[str]:
    """One indented line per deselect, carrying the reason it was allowed to run with."""
    return [f'   deselect {one} — WHY="{why.strip()}"' for one in deselects]


def run_guarded(
    argv: Sequence[str], *, cap_mb: int, timeout: int, receipt: Path
) -> tuple[int, str]:
    """Run under the guard, echo the child's output to stderr, return its code and bounded tail.

    The child's stdout+stderr go to *our* stderr, not to our stdout: the summary line is the only
    thing on stdout; the log is echoed in full, but only the last `tests_reds.TAIL_BYTES` are held.
    """
    env = {
        **os.environ,
        "MEMGUARD_RECEIPT": str(receipt),
        "MEMGUARD_QUIET": "1",  # the guard's line would be a second summary; ours carries it
        "TDTOBS_PYTEST_COUNTS": str(receipt.with_suffix(".counts.json")),
    }
    command = ["sh", str(GUARD), str(cap_mb), str(timeout), *argv]
    # A fixed argv, no shell, paths composed here: the one process this tool starts is the run.
    done = subprocess.Popen(  # noqa: S603
        command,
        cwd=REPO,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    held = ""
    if done.stdout is not None:
        for line in done.stdout:
            sys.stderr.write(line)
            held = (held + line)[-tests_reds.TAIL_BYTES :]
    sys.stderr.flush()
    return done.wait(), held


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tests_cmd.py", description=__doc__.splitlines()[0])
    parser.add_argument("--files", default=os.environ.get("TDTOBS_TESTS_FILES", ""))
    parser.add_argument("--why", default=os.environ.get("TDTOBS_TESTS_WHY", ""))
    parser.add_argument("--deselect", action="append", default=[], metavar="NODEID")
    parser.add_argument(
        "--timeout", type=int, default=int(os.environ.get("TDTOBS_TESTS_TIMEOUT", 600))
    )
    parser.add_argument("--mem", type=int, default=int(os.environ.get("TDTOBS_TESTS_MEM", 4000)))
    parser.add_argument("--args", default=os.environ.get("TDTOBS_TESTS_ARGS", ""))
    args = parser.parse_args(argv)

    entries = [*args.deselect, os.environ.get("TDTOBS_TESTS_DESELECT", "")]
    files, deselects = files_from(args.files), [w for e in entries for w in e.split()]
    if (why := refusal(files, deselects, args.why)) is not None:
        print(why, file=sys.stderr)
        return 2
    try:
        width = clamped_workers()  # the profile clamp; a malformed knob refuses before pytest
    except SuiteConfigError as exc:
        print(f"tests: exit 2 — NOT MEASURED: {exc}", file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory(prefix="tdt-tests-") as tmp:
        receipt = Path(tmp) / "guard.receipt"
        code, output = run_guarded(
            observed(child(files, deselects, args.args, width=width)),
            cap_mb=args.mem,
            timeout=args.timeout,
            receipt=receipt,
        )
        guard, counts = guard_of(receipt), counts_of(receipt)
        took, peak = (guard.seconds, guard.peak_mb) if guard else (None, None)
        workers = (
            f"xdist -n {width} on {nproc()} core(s)"
            if len(files) >= PARALLEL_FROM
            else f"serial on {nproc()} core(s)"
        )
        print(summary_line(counts, seconds=took, peak_mb=peak, code=code, workers=workers))
        text = tests_reds.with_observer_logs(output)
        reds = tests_reds.red_lines(text, tests_reds.RED_SHOWN)
        for line in [*reds, *deselect_lines(deselects, args.why)]:
            print(line)
        if (missed := ignored_deselect_line(deselects, counts)) is not None:
            print(missed)
        print(cap_line(files, args.mem), fold_receipt(), sep="\n")
    # `make` returns 2 for ANY failed recipe, so the target's status cannot say 1 from 2: the
    # child's own code is the last line this prints, to stderr, the rule `make verdict` follows.
    print(
        f"tests: exit {code} (the child's own; make reports 2 for any failed recipe)",
        file=sys.stderr,
    )
    return code


if __name__ == "__main__":
    sys.exit(main())
