"""`make verify-changed`: the scoped gate, composed from three pieces that already exist.

The gate a lane runs today is `make verify-fast`, and its two halves disagree about scope. The
static half is scoped: `verify-static-changed` lints the python files the branch touched and says
`no python changed — the linters are skipped, not passed`. The suite half is not: the `suite` stage
runs `backend/tests harness/tests scripts/tests scripts/edition_reel/tests -x -q -m 'not slow'` for
a one-line edit, at the cost of the whole tree. So the same target is cheap for a doc fix and
expensive for a comment, and nothing in between.

This target is the composition, in one order, with one selection:

1. **static** — `make verify-static-changed`, the scoped linters and the two doc sweeps;
2. **tests** — the selection `scripts/impact.py` computes: the changed python files' reverse import
   closure, and the tests that reach them through it. `make impact-base` *prints* that selection and
   this *runs* it, from the same `selection()` — a second path would eventually disagree;
3. **the receipt** — one line saying what ran, what it cost, what was selected out of what, and
   what was left out and why. `make tests` already lands the pytest run in the lake as a `receipt`
   row (peak, seconds, command, exit, sha), so the run is visible to `make verdict`.

**The base is the resolver's, not a default.** `scripts/verdict_base.py` owns "which commit this
lane diffs against" — `--base`, else the sha this checkout's claim recorded, else the merge base
with main — and this target reads that answer instead of carrying `origin/main` as its own. The
composed gate and its static stage now refuse the same guessed base in the same words, and the
receipt opens with the base and the clause for choosing it.

**The fallback is the honesty of the whole thing.** The import graph is static and blind by
construction to a subprocess, a fixture, a `conftest.py` and a declared plugin load site. When it
cannot attribute a change it prints the reason and runs the whole suite instead. A scoped gate that
silently ran fewer tests than the risk would be worse than the slow one it replaced.

Exit: the child's own code — the static stage's, the selected run's, or the whole suite's. Never a
summary's, and never a pipeline's (the defect `scripts/tests_cmd.py` was written to end).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path

#: A child's own exit code, `subprocess.run`'s shape: a test injects a fake, a real run does not.
Runner = Callable[..., "subprocess.CompletedProcess[str]"]

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# The sibling scripts import one another by bare name (`verdict_base`, `quick_affected`): that is
# what `scripts/` on the path means when one of them is run as a script, and pytest imports this
# file as a package member, so the directory is named here once instead of the base growing a
# second resolver.
sys.path.insert(0, str(ROOT / "scripts"))

import base_refusal  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script

# The one selection path, and the depth cap it is bounded by: reading the cap from the module
# `impact` already imported is one place for the fact, not two.
from scripts.impact import MAX_LIST, Selection, selector_closure  # noqa: E402
from scripts.impact import select as impact_select  # noqa: E402

#: The selection, injectable for the same reason as the runner: this composition is a function of
#: two facts -- what is selected, and what a child returned -- so a test states both and proves the
#: order without a 700-second suite.
Selector = Callable[[Path, str], Selection]


def verdict(code: int) -> str:
    """`green`, or `red, exit N (make's code, not a count)`.

    Both children here are `make` targets, and make returns 2 for any recipe that failed: the
    parenthesised number read as a failure count, and a lane reported `verify-changed: red (2)` to
    its manager as "two failures" (14 Dec). The counts are the child's own summary line, printed
    above this receipt because the child inherits stdio; this line must not look like them.
    """
    return "green" if code == 0 else f"red, exit {code} (make's code, not a count)"


def _run(argv: list[str], run: Runner) -> tuple[int, float]:
    """Run a child in this tree, return its own exit code and the seconds it took.

    No shell and no pipe: the exit code is the child's, unchanged, which is the lesson
    `scripts/tests_cmd.py` records -- `| tail -5` made a red suite read green. The child inherits
    this process's stdio on purpose: a gate's output is the reader's evidence, and capturing a
    whole suite to re-print it would hold megabytes for nothing.

    `run` is a parameter with `subprocess.run` as its default, which is the shape
    `scripts/verify_stages.py` already uses: a reference, not a spawn call site, so the raw-runner
    fence counts nothing here -- and a test can pass a fake.
    """
    started = time.monotonic()
    done = run(("make", *argv), cwd=ROOT, check=False)
    return done.returncode, time.monotonic() - started


def main(
    argv: list[str] | None = None, *, run: Runner = subprocess.run, select: Selector = impact_select
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base",
        default=None,
        metavar="REV",
        help="the ref this lane is against; default: the claim this checkout recorded, else the "
        "merge base with main (scripts/verdict_base.py owns the choice and prints the reason)",
    )
    args = parser.parse_args(argv)
    # The base is resolved, not defaulted. `origin/main` used to be the default here while the
    # static stage had just learned to refuse it: on this feature line that named a base 1 082
    # commits behind HEAD, so the composed gate graded 735 files of other lanes' work and called
    # its own static stage's refusal `static red`. One resolver, and it refuses in one voice.
    chosen = verdict_base.resolve(args.base)
    if refusal := base_refusal.stale_guess(chosen):
        print(f"verify-changed: exit 2 — NOT MEASURED: {refusal}")
        return 2
    base = chosen.ref
    print(f"verify-changed: base {base} - {chosen.why}")
    started = time.monotonic()

    static_code, static_seconds = _run(["verify-static-changed", f"BASE={base}"], run)
    if static_code != 0:
        print(
            f"verify-changed: static red after {static_seconds:.1f} s — "
            "the suite is not run until the static stage is green"
        )
        return static_code

    found = select(ROOT, base)
    # `not removed` is load-bearing: a branch that *only* deletes arrives with `changed == ()` (the
    # ACMR diff cannot see a removal), and treating that as a doc-only branch ran nothing and
    # printed a green -- the one shape of this gate that reports a pass it did not earn.
    if not found.fallback and not found.changed and not found.removed:
        # A doc-only branch. The static stage *is* the whole answer for it -- it carries the two
        # doc sweeps -- and running 7 739 tests for a sentence would be the defect this target
        # exists to name. Said out loud, so the emptiness is a measurement and not an accident.
        print(
            "verify-changed: no python changed against the base — the suite is not run, and the"
            f" static stage above is the whole answer ({static_seconds:.1f} s)"
        )
        return 0
    if found.fallback or not found.tests:
        why = found.fallback or "empty selection: no test reaches these files through an import"
        print(f"verify-changed: fell back to the whole suite — {why}")
        if found.cap_hit:
            cap = selector_closure.MAX_TEST_DEPTH
            print(
                f"  cap hit: {len(found.cap_hit)} file(s) sit more than {cap} import edges away"
                " and are NOT selected: " + ", ".join(found.cap_hit[:MAX_LIST])
            )
        suite_code, suite_seconds = _run(["verify-fast"], run)
        print(
            f"verify-changed: whole suite {verdict(suite_code)}"
            f" · static {static_seconds:.1f} s + suite {suite_seconds:.1f} s"
            f" = {time.monotonic() - started:.1f} s"
        )
        return suite_code

    missed = found.universe - len(found.tests)
    print(
        f"verify-changed: selected {len(found.tests)} of {found.universe} test file(s);"
        f" {missed} not selected, none of them reached from the change by"
        f" {found.rule or 'imports'}"
    )
    code, tests_seconds = _run(["tests", found.files_arg()], run)
    # The receipt carries the cap's cost: on a green run `depth ≤ 4 dropped 40 file(s)` is the
    # difference between "this selection is the risk" and "this selection is what a bound allowed".
    print(
        f"verify-changed: {verdict(code)}"
        f" · static {static_seconds:.1f} s + tests {tests_seconds:.1f} s"
        f" = {time.monotonic() - started:.1f} s"
        f" · selected by {found.rule or 'imports'}"
        f" · {found.cap_cost()}"
        f" · selection {found.command()}"
    )
    return code


if __name__ == "__main__":
    sys.exit(main())
