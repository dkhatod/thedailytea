"""The local prepush gate: CI floor, cheap docs and derived gates, composed not re-spelled.

`make prepush [BASE=<sha>] [ARGS=--dry-run|--derived]` is what a lane runs before pushing. It is
a thin composition of owners that already exist:

- `derived` runs the light CI-parity derived gates through their owners: `size-pins`
  (`scripts/size_pins.py --check`, the worktree budget/name pins) always runs ahead of the floor,
  so a dirty tree meets it too; the `--derived` selection also runs `wall-signal`
  (`scripts/tip_stamps.py --signal`, the HEAD certificate). `ARGS=--derived` runs only those
  two owners (seconds, no base, no tests, no heavy lock); the full run leaves wall-signal to the
  floor's own stage, which runs the same owner once;
- `diff-check` runs `git diff --check <base>` so whitespace and blank-line-at-EOF reds (the #156
  class) fail locally instead of in CI;
- `docs-examples` runs `scripts/check_examples.py --no-run` and refuses any documented command
  naming a missing target or script (the static layer, zero children);
- the floor is `scripts/land_check.py`'s own run: wall-signal, owner-tests
  (`scripts/verify_changed.py` and `verify-static-changed`, whose selected tests are non-`-x`),
  parity trio, sizes, static delta, comments, pins (`scripts/rederive.py` rewrites stale derived
  files and names the commit step), tip-audit. citations/freshness/headings/vocab and
  ruff/format live inside the static stages; concepts and scripts inventory live in the pins
  stage's rederive.

The slow private-corpus truth run (`corpus-quality`) is skipped here and said out loud: CI has no
corpus so its floor reports it NOT MEASURED, and `make land-corpus` remains the repo-context
command. Every selected stage runs, so one red never hides the next: any red stage returns 1,
and only a whole run with no red is NOT MEASURED (2). The gate is bounded to the selected owner
tests and the floor's own caps. The full floor is heavy (owner-tests and wall refresh): follow
the workflow's single-heavy-slot + memguard convention; the `--derived` selection is light and
needs neither. Exit: 0 green, 1 red, 2 NOT MEASURED (no base, a base not in this repo, a shallow
wall signal, or a required tool missing/timed out); each row names the tool's own exit. CI
remains the gate; this is its local parity check.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_check  # noqa: E402  # pyrefly: ignore[missing-import]
import static_changed  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

Runner = Callable[..., Ran]
NOT_MEASURED = 2
RED = 1
CHECK_TIMEOUT = 120.0
EXAMPLES_TIMEOUT = 120.0
UNRUNNABLE = re.compile(r"(\d+) unrunnable")
LINE_CAP = 6
DERIVED_TIMEOUT = 60.0
SIZE_PINS = ("size-pins", ("scripts/size_pins.py", "--check"), RED)
WALL_SIGNAL = ("wall-signal", ("scripts/tip_stamps.py", "--signal"), NOT_MEASURED)
DERIVED = (SIZE_PINS, WALL_SIGNAL)


def _output(ran: Ran) -> str:
    return f"{ran.stdout}\n{ran.stderr}"


def _bounded(output: str, cap: int = LINE_CAP) -> list[str]:
    return [line.strip() for line in output.splitlines() if line.strip()][:cap]


def resolve_base(explicit: str | None) -> tuple[str, str]:
    """The lane base through `scripts/static_changed.py`'s owner, plus why it was chosen."""
    ref, why, _source = static_changed.base_for(explicit)
    return ref, why


def valid_base(base: str, root: Path, run: Runner = proc.run) -> bool:
    """Whether `base` is a commit sha this checkout can resolve, as land-check requires."""
    if not land_check.SHA.fullmatch(base):
        return False
    asked = run(
        ("git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"),
        cwd=root,
        timeout=60,
    )
    return asked.code == 0


def diff_check(base: str, root: Path, run: Runner = proc.run) -> tuple[int, str]:
    """`git diff --check <base>`: trailing whitespace, conflict markers and blank EOF lines."""
    started = time.monotonic()
    ran = run(("git", "diff", "--check", base), cwd=root, timeout=CHECK_TIMEOUT)
    seconds = time.monotonic() - started
    if ran.code == 0:
        return 0, f"git diff --check {base}: clean ({seconds:.1f} s)"
    if ran.unavailable or ran.timed_out:
        why = "timed out" if ran.timed_out else "could not run"
        return NOT_MEASURED, (
            f"git diff --check {base}: NOT MEASURED — git {why} (exit {ran.code}, {seconds:.1f} s)"
        )
    lines = _bounded(_output(ran))
    detail = f"git diff --check {base}: whitespace/EOF red (git exit {ran.code}, {seconds:.1f} s)"
    return RED, detail + "".join(f"\n  diff: {one[:200]}" for one in lines)


def docs_examples(root: Path, run: Runner = proc.run) -> tuple[int, str]:
    """The zero-child docs example layer: every documented target/script must exist."""
    started = time.monotonic()
    ran = run(
        (sys.executable, "scripts/check_examples.py", "--no-run"),
        cwd=root,
        timeout=EXAMPLES_TIMEOUT,
    )
    out = _output(ran)
    seconds = time.monotonic() - started
    if ran.unavailable or ran.timed_out:
        why = "timed out" if ran.timed_out else "could not run"
        return NOT_MEASURED, (
            f"NOT MEASURED: check_examples --no-run {why} (exit {ran.code}, {seconds:.1f} s)"
        )
    matches = UNRUNNABLE.findall(out)
    if not matches:
        return NOT_MEASURED, (
            f"NOT MEASURED: check_examples printed no unrunnable count (exit {ran.code},"
            f" {seconds:.1f} s)"
        )
    if ran.code not in (0, 3):
        first = _bounded(out, 1)
        why = first[0][:160] if first else "no output"
        return RED, f"check_examples --no-run: exit {ran.code} — {why} ({seconds:.1f} s)"
    count = int(matches[-1])
    if count:
        rows = [line.strip() for line in out.splitlines() if UNRUNNABLE.search(line)][:3]
        detail = f"{count} documented command(s) unrunnable — fix the missing target/script"
        detail += "".join(f"\n  example: {one[:200]}" for one in rows)
        return RED, f"{detail} ({seconds:.1f} s)"
    return 0, f"check_examples --no-run: 0 unrunnable ({seconds:.1f} s)"


def plan_lines(base: str, why: str) -> list[str]:
    """The dry-run plan, read from land_check's own stage list rather than a copy."""
    stages = [name for name in land_check.CHECK_STAGES if name != "corpus-quality"]
    return [
        f"prepush: dry-run — base {base} ({why})",
        f"prepush: plan diff-check · git diff --check {base}",
        "prepush: plan docs-examples · scripts/check_examples.py --no-run (static layer)",
        "prepush: plan derived · scripts/size_pins.py --check ahead of the floor (light;"
        " floor owns wall-signal + pins)",
        f"prepush: plan floor · scripts/land_check.py --base {base} — stages: {', '.join(stages)}",
        "prepush: plan floor owners · scripts/verify_changed.py (owner tests, non -x),"
        " scripts/rederive.py (pins), scripts/static_delta.py, scripts/check_sizes.py,"
        " scripts/check_comments.py, scripts/tip_stamps.py, tip-audit",
        "prepush: plan corpus-quality · skipped — bounded local prepush leaves the"
        " private-corpus run to make land-corpus",
        "prepush: dry-run — nothing ran; CI remains the gate",
    ]


def derived_plan_lines() -> list[str]:
    """The `--derived` dry-run plan: the two light owners, no base and no heavy floor."""
    return [
        "prepush: dry-run — derived selection (light; no base, no tests, no heavy lock needed)",
        "prepush: plan size-pins · scripts/size_pins.py --check (worktree budgets + >= 50 pins)",
        "prepush: plan wall-signal · scripts/tip_stamps.py --signal (HEAD certificate)",
        "prepush: dry-run — nothing ran",
    ]


def _derived_row(
    entry: tuple[str, tuple[str, ...], int], root: Path, run: Runner
) -> tuple[str, int, str]:
    """Run one derived owner and read its own exit; only its declared exit 2 is NOT MEASURED."""
    name, argv, not_measured = entry
    started = time.monotonic()
    ran = run((sys.executable, *argv), cwd=root, timeout=DERIVED_TIMEOUT)
    seconds = time.monotonic() - started
    command = " ".join(argv)
    lines = [line.strip() for line in _output(ran).splitlines() if line.strip()]
    if ran.unavailable or ran.timed_out:
        why = "timed out" if ran.timed_out else "could not run"
        return (
            name,
            NOT_MEASURED,
            (f"{command}: NOT MEASURED — tool {why} (exit {ran.code}, {seconds:.1f} s)"),
        )
    if ran.code == 0:
        said = lines[-1][:160] if lines else "clean"
        return name, 0, f"{command}: {said} ({seconds:.1f} s)"
    if ran.code == 2 and not_measured == NOT_MEASURED:
        said = lines[-1][:160] if lines else "exit 2"
        return name, NOT_MEASURED, f"{command}: {said} ({seconds:.1f} s)"
    detail = f"{command}: red (exit {ran.code}, {seconds:.1f} s)"
    detail += "".join(f"\n  {line[:200]}" for line in lines[:LINE_CAP])
    return name, RED, detail


def run_derived(
    root: Path = ROOT,
    run: Runner = proc.run,
    entries: tuple[tuple[str, tuple[str, ...], int], ...] = DERIVED,
) -> list[tuple[str, int, str]]:
    """Run the selected derived owners in order; each row names the tool's own exit."""
    return [_derived_row(entry, root, run) for entry in entries]


def _finish(rows: list[tuple[str, int, str]], green: str) -> int:
    """The worst verdict: red beats NOT MEASURED, and a clean run returns 0."""
    red = [name for name, code, _detail in rows if code == RED]
    unmeasured = [name for name, code, _detail in rows if code == NOT_MEASURED]
    if red:
        print(
            f"prepush: red — {len(red)} stage(s) red ({', '.join(red)}); fix the red rows above."
            " Derived: size pins -> uv run python scripts/size_pins.py --write; wall stamps ->"
            " commit then uv run python scripts/rederive.py; commit the rewritten files, then"
            " re-run."
        )
        if unmeasured:
            print(f"prepush: also NOT MEASURED: {', '.join(unmeasured)}")
        return RED
    if unmeasured:
        print(f"prepush: exit 2 — NOT MEASURED: {', '.join(unmeasured)}; no stage red")
        return NOT_MEASURED
    print(green)
    return 0


def main(
    argv: list[str] | None = None,
    *,
    root: Path = ROOT,
    run: Runner = proc.run,
    floor: Callable[..., int] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base",
        metavar="REF",
        help="the ref this lane is against; default: the claim or upstream merge-base via"
        " scripts/static_changed.py (same owner as make land-check)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="resolve the base and print every stage and command; run no checks",
    )
    parser.add_argument(
        "--derived",
        action="store_true",
        help="run only the light CI-parity derived gates (size pins + HEAD wall signal): no base,"
        " no tests, no heavy lock",
    )
    args = parser.parse_args(argv)
    if args.derived:
        if args.dry_run:
            for line in derived_plan_lines():
                print(line)
            return 0
        rows: list[tuple[str, int, str]] = []
        for name, code, detail in run_derived(root, run):
            rows.append((name, code, detail))
            print(f"prepush: {name:<14} · exit {code} · {detail}", flush=True)
        return _finish(
            rows, "prepush: derived green — light derived gates green (no heavy lock needed)"
        )
    base, why = resolve_base(args.base)
    if not base:
        print(f"prepush: exit 2 — NOT MEASURED: {why}", file=sys.stderr)
        return NOT_MEASURED
    if not valid_base(base, root, run):
        print(
            f"prepush: exit 2 — NOT MEASURED: BASE {base!r} is not a commit sha in this repo",
            file=sys.stderr,
        )
        return NOT_MEASURED
    if args.dry_run:
        for line in plan_lines(base, why):
            print(line)
        return 0
    print(f"prepush: base {base} ({why})")
    rows: list[tuple[str, int, str]] = []
    for name, action in (
        ("diff-check", lambda: diff_check(base, root, run)),
        ("docs-examples", lambda: docs_examples(root, run)),
    ):
        code, detail = action()
        rows.append((name, code, detail))
        print(f"prepush: {name:<14} · exit {code} · {detail}", flush=True)
    for name, code, detail in run_derived(root, run, entries=(SIZE_PINS,)):
        rows.append((name, code, detail))
        print(f"prepush: {name:<14} · exit {code} · {detail}", flush=True)
    print(
        "prepush: corpus-quality · skipped · bounded local prepush leaves the private-corpus"
        " run to make land-corpus",
        flush=True,
    )
    started = time.monotonic()
    invoke = floor or (
        lambda selected, **kwargs: land_check.run_checks(selected, **kwargs, include_corpus=False)
    )
    raw_floor = invoke(base, root=root, run=run)
    floor_code = 0 if raw_floor == 0 else (NOT_MEASURED if raw_floor == NOT_MEASURED else RED)
    floor_detail = f"land_check.py --base {base}"
    if raw_floor not in (0, RED, NOT_MEASURED):
        floor_detail += f" (land_check exit {raw_floor})"
    rows.append(("floor", floor_code, floor_detail))
    print(
        f"prepush: {'floor':<14} · exit {floor_code} · {floor_detail}"
        f" ({time.monotonic() - started:.1f} s)",
        flush=True,
    )
    return _finish(rows, f"prepush: green — floor and docs checks green against {base}")


if __name__ == "__main__":
    sys.exit(main())
