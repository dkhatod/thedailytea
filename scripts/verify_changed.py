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
   what was left out and why. The selected pytest runs through `observe run verify-changed`
   (`TDTOBS_TESTS_OBSERVE`), so the lake holds a **test-bearing** run with `test_results`; the
   gate records `selection_runs.run_id` as that run's id (the fallback joins the inner
   `verify-fast` run), and a stage whose observed run never started records a `sel-…` selection
   id the report shows as *not measured*. `make tests` on its own stays receipt-only.
   **Every run also records the nodeid-level shadow selection** — once per run, default on, from
   the same `selector.select_tests` the landing reads: the escape loop's denominator is a
   nodeid-level row at `head_sha`, and this lights it on every lane and PR, not only at
   landings. Recording is telemetry: a lake problem prints `selection NOT recorded: <reason>` (or
   `shadow selection NOT recorded: <reason>`) and **never changes the gate's exit code**.

**The base is the resolver's, not a default.** `scripts/verdict_base.py` owns "which commit this
lane diffs against" — `--base`, else the sha this checkout's claim recorded, else
`scripts/base_refusal.py::start_sha()` (the merge-base with the branch's upstream `@{upstream}`,
never a hard-coded `origin/main`) — and this target reads that answer instead of carrying a
guessed ref as its own. A branch with no upstream refuses exit 2 with `pass BASE=<sha>`. The
composed gate and its static stage refuse the same guessed base in the same words, and the
receipt opens with the base and the clause for choosing it.

**The fallback is the honesty of the whole thing.** The import graph is static and blind by
construction to a subprocess, a fixture, a `conftest.py` and a plugin load site with no declared
row; a `[[visibility.data_edges]]` row names the owning tests of the path-opened plugin packages
and `backend/vulture_whitelist.py`. When it cannot attribute a change it prints the reason and runs
the whole suite instead. A scoped gate that
silently ran fewer tests than the risk would be worse than the slow one it replaced.

**A skipped owning test is not a pass.** Measured 18 Dec (rot #9, review-edition-api-leak-1):
without `TEST_DATABASE_URL` the gate exited 0 and printed green — 44 passed, 20 skipped — while
all 19 selected `test_edition_api.py` DB tests skipped invisibly. The receipt now reports
`passed/failed/skipped` from the observed run's `test_results` rows, and the gate exits 2
NOT MEASURED naming the file(s), the skip reason and the missing env var when a selected test
skipped for a required environment (any `TEST_DATABASE_URL`/`DATABASE_URL`-style name) or when
a selected file's every test skipped for a reason that is not a private-material guard. Whole-file
private-material skips (absent `harness-local/` corpus/showcase/reel, the fresh-clone
`requires_private_material` reasons) stay green-allowed; the rule is one owner,
`scripts/skip_guard.py`. When no observed run exists (a fake runner in a test, the frontend
target) the line says `skips not measured` rather than inventing a count.

**The plan is the receipt's file list, and it is printed after the verdict.** The discovery layer
(`make find` since retired; `measure`, `owns`) was unused because nothing broke when a lane
skipped it, so the one place every lane already stands now says what it ran: the test files
attributable to the diff, each with the one command that runs it, and a line naming
`make owns TERM=` when the change has no single subject. It is read off the same `Selection`,
and the same `route()`, the run was given — never off a second listing — so a plan is worth
printing only where it *equals* what ran. `--plan`
prints that block alone, for piping, and exits 1 when it names no test: when the graph cannot
attribute the change it says so and names the suite the gate will run instead, and an empty plan
that exits 0 would read as a pass.

Exit: the child's own code — the static stage's, the selected run's, or the whole suite's. Never a
summary's, and never a pipeline's (the defect `scripts/tests_cmd.py` was written to end).
"""

from __future__ import annotations

import argparse
import math
import os
import shlex
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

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
import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import verdict_base  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from land_suite_config import OWNER_TESTS_CAP_ENV  # noqa: E402  # pyrefly: ignore[missing-import]
from tools.test_visibility import install_plan, obligations, reconcile_cli  # noqa: E402

# The one selection path, and the depth cap it is bounded by: reading the cap from the module
# `impact` already imported is one place for the fact, not two.
from scripts import impact_frontend, selection_bounds, skip_guard  # noqa: E402
from scripts.impact import MAX_LIST, Selection, selector_closure  # noqa: E402
from scripts.impact import select as impact_select  # noqa: E402

#: The selection, injectable for the same reason as the runner: this composition is a function of
#: two facts -- what is selected, and what a child returned -- so a test states both and proves the
#: order without a 700-second suite.
Selector = Callable[[Path, str], Selection]

#: Test files the plan prints one per line. Eight, not ten: the block also carries its header and,
#: when the change has no single subject, the index verb, and the whole plan is a ten-line budget.
#: A longer selection gets the one command that runs all of it -- the command this gate ran -- so
#: the plan never shortens its own file list to fit.
PLAN_FILES = 8


def verdict(code: int) -> str:
    """`green`, or `red, exit N (make's code, not a count)`.

    Both children here are `make` targets, and make returns 2 for any recipe that failed: the
    parenthesised number read as a failure count, and a lane reported `verify-changed: red (2)` to
    its manager as "two failures" (14 Dec). The counts are the child's own summary line, printed
    above this receipt because the child inherits stdio; this line must not look like them.
    """
    return "green" if code == 0 else f"red, exit {code} (make's code, not a count)"


def unattributed(found: Selection) -> str:
    """Why no single test file is attributable, in the words the plan prints.

    Three shapes, and each is a measurement rather than a gap: the graph refused to attribute the
    change (its own reason), the branch changed nothing the selection reads (no python, no
    deletion, no declared data edge), or the graph named no test.
    """
    if found.fallback:
        return found.fallback
    if not found.changed and not found.removed and not found.data:
        return "no python changed against the base — the static stage is the whole answer"
    return "empty selection: no test reaches these files through an import"


#: What the gate does with a selection: the whole suite, the selected files, or nothing at all
#: because the branch changed no python. Named so the run and the plan read one decision.
DOC_ONLY = "doc-only"
WHOLE_SUITE = "suite"
SELECTED = "selected"


def _tests_target(found: Selection) -> str:
    """The make target that runs `found.tests`: python's `tests` or the frontend's `tests-fe`."""
    return "tests-fe" if found.runner == "frontend" else "tests"


def _suite_target(found: Selection) -> str:
    """The floor a fallback runs: the whole python gate, or the frontend suite + smoke."""
    return "tests-fe" if found.runner == "frontend" else "verify-fast"


def route(found: Selection) -> str:
    """The branch `main` takes, in one place so the plan cannot read a different one.

    `impact.select` sets `fallback` **with `tests` left intact** on three of its rungs -- `blind`
    (`no importer: …`), `loaded` and `removed-and-not-naming` -- and the gate hands the whole suite
    back on `fallback` whatever `tests` says. A plan that read `tests` alone named files from a run
    that executed none of them: "edit one imported module and one file nothing imports" arrived
    here as `fallback` *plus* a test file, and `--plan` printed it as the plan. That is the lie
    this lane exists to refuse, one branch over from where it was refused.
    """
    if (
        not found.fallback
        and not found.changed
        and not found.removed
        and not found.data
        and not found.tests
    ):
        return DOC_ONLY
    if found.fallback or not found.tests:
        return WHOLE_SUITE
    return SELECTED


def plan_lines(found: Selection) -> list[str]:
    """The plan: the test files attributable to this diff, each with the command that runs it.

    Read off the same `Selection` and the same `route()` the run reads, never off a second listing:
    a plan is worth printing only where it *equals* what ran, and one that names a test the run
    skips is a lie with a friendly face. Ten lines at most.
    """
    kind = route(found)
    if kind != SELECTED:
        lines = [f"plan: no test is attributable to these files — {unattributed(found)}"]
        if kind == WHOLE_SUITE:
            # `impact-base` already answers this in these words: the selection is not the answer
            # and the floor is the suite. The plan names the command the gate will actually run,
            # because a reader piping `--plan` has nothing else to go on.
            lines.append(f"  the gate runs the whole suite instead: make {_suite_target(found)}")
        lines += [f"  {line}" for line in obligations.explain_lines(found.obligation_eval)]
        return lines
    scope = f"{len(found.tests)} test file(s) against {found.base}"
    if len(found.tests) > PLAN_FILES:
        # One command names every file, and it is the one this gate ran: nothing is dropped to
        # fit the budget, which is the only way a capped plan could lie about a set.
        lines = [f"plan: {scope} — one command, the one this gate runs:", f"  {found.command()}"]
    else:
        target = _tests_target(found)
        lines = [f"plan: {scope}, each with the one command that runs it"]
        lines += [f"  {test} — make {target} FILES={test}" for test in found.tests]
    areas = sorted({path.split("/", 1)[0] for path in found.changed or found.removed or found.data})
    if len(areas) > 1:
        # A change spread over areas has no single subject, and the import graph is the wrong index
        # for "what is this about": the domain-noun map is the right one, named so it can be used.
        lines.append(
            f"  the subject is unclear ({len(areas)} areas: {', '.join(areas)}) —"
            " `make owns TERM=<a domain noun>` names who owns it"
        )
    lines += [f"  {line}" for line in obligations.explain_lines(found.obligation_eval)]
    return lines


def print_plan(found: Selection, frontend: Selection | None = None) -> int:
    """`--plan`: the plan alone, and a non-zero exit unless it names tests that will run.

    An empty plan that exits 0 is the empty success this lane exists to end: a pipe, or a lane,
    would read "nothing to run" as "nothing failed". 1 is this mode's own "nothing attributable"
    -- 2 stays the refused base's, and a plan never spends a child to answer. The frontend
    selection is printed beside the python one whenever it has something to say (a fallback is
    something to say); an empty frontend half adds no line and does not change the verdict.
    """
    stages = [found]
    if frontend is not None and route(frontend) != DOC_ONLY:
        stages.append(frontend)
    for stage in stages:
        for line in plan_lines(stage):
            print(line)
    kinds = [route(stage) for stage in stages]
    if any(kind == WHOLE_SUITE for kind in kinds):
        return 1
    return 0 if any(kind == SELECTED for kind in kinds) else 1


def _run_command(command: str, run: Runner) -> tuple[int, float]:
    argv = tuple(shlex.split(command))
    started = time.monotonic()
    done = run(argv, cwd=ROOT, check=False)
    return done.returncode, time.monotonic() - started


def _run_obligation_checks(commands: tuple[str, ...], run: Runner) -> int:
    worst = 0
    for command in commands:
        code, seconds = _run_command(command, run)
        if code < 0:
            code = 128 - code
        state = "green" if code == 0 else f"red, exit {code}"
        print(f"verify-changed: derived check {command} — {state} · {seconds:.1f} s")
        worst = max(worst, code)
    return worst


def _run(argv: list[str], run: Runner, env: dict[str, str] | None = None) -> tuple[int, float]:
    """Run a child in this tree, return its own exit code and the seconds it took.

    No shell and no pipe: the exit code is the child's, unchanged, which is the lesson
    `scripts/tests_cmd.py` records -- `| tail -5` made a red suite read green. The child inherits
    this process's stdio on purpose: a gate's output is the reader's evidence, and capturing a
    whole suite to re-print it would hold megabytes for nothing.

    `run` is a parameter with `subprocess.run` as its default, which is the shape
    `scripts/verify_stages.py` already uses: a reference, not a spawn call site, so the raw-runner
    fence counts nothing here -- and a test can pass a fake. `env` is merged over this process's
    environment for the child only (the guard's row-copy path, never a widened os.environ).
    """
    started = time.monotonic()
    extra = {"env": {**os.environ, **env}} if env else {}
    done = run(("make", *argv), cwd=ROOT, check=False, **extra)
    return done.returncode, time.monotonic() - started


# why: TDTOBS_VERIFY_CACHE=0 is the explicit opt-out from lake reuse · ADR-0199
CACHE_ENV = "TDTOBS_VERIFY_CACHE"


def _cache_hit(found: Selection, kind: str, cache: Callable[..., Any] | None) -> Any:
    """The lake cache's hit plan for a selected python stage, or None to measure normally.

    Only the python selected path is cached: the whole-suite fallback and the frontend target
    have no nodeid-level `test_results` at this sha/env. Every miss prints its exact reason
    before the gate reruns; a cache failure never changes the gate's exit code.
    """
    if kind != SELECTED or _tests_target(found) != "tests":
        return None
    if os.environ.get(CACHE_ENV, "") == "0":
        print(f"verify-changed: cache miss: {CACHE_ENV}=0 (opt-out)")
        return None
    try:
        if cache is not None:
            plan = cache(ROOT, found.tests)
        else:
            from tools.test_visibility import run_cache

            plan = run_cache.check(ROOT, found.tests)
    except Exception as exc:  # telemetry may never fail the gate
        print(f"verify-changed: cache skipped: {type(exc).__name__}: {exc}")
        return None
    if getattr(plan, "hit", False):
        if getattr(plan, "warning", ""):
            print(f"verify-changed: {plan.warning}")
        return plan
    reason = getattr(plan, "reason", "") or "no reason recorded"
    print(f"verify-changed: cache miss: {reason}")
    if getattr(plan, "warning", ""):
        print(f"verify-changed: {plan.warning}")
    return None


#: The observer stage the gate's selected child runs under, and the child env that lets it:
#: `TDTOBS_RUN_ID_OUT` names the gate's private run-id file, `TDTOBS_TESTS_OBSERVE` asks
#: `make tests` to wrap its guarded pytest in `observe run <stage>` (a receipt alone has no
#: `test_results`, so it can never join the selection).
OBSERVE_STAGE = "verify-changed"
RUN_ID_OUT_ENV = "TDTOBS_RUN_ID_OUT"
OBSERVE_ENV = "TDTOBS_TESTS_OBSERVE"
# why: keep startup and the receipt inside the owner-tests step after the static stage · land_check
# why: CI static measured 33 s of the step, so 30 s still leaves the child killed first · land_check
OWNER_TESTS_MARGIN = 30.0


def _child_env(run_file: Path) -> dict[str, str]:
    """The env for one stage's child: its observed run publishes the run id to `run_file`."""
    return {RUN_ID_OUT_ENV: str(run_file), OBSERVE_ENV: OBSERVE_STAGE}


def _selected_timeout(static_seconds: float) -> str | None:
    """The `TIMEOUT=` for `make tests` under `land-check`'s owner-tests cap, else `None`.

    `land_check` puts `TDTOBS_OWNER_TESTS_CAP` on the owner-tests step's child, so the selected
    pytest gets the same owner-tests wall the outer step allows instead of `Makefile`'s 600 s
    manual default. The static stage's measured seconds and a margin come off first, so the child
    times out and the audit can say NOT MEASURED inside the outer cap rather than being killed.
    A manual `make verify-changed` has no cap env and leaves `TIMEOUT ?= 600` in force.
    """
    raw = os.environ.get(OWNER_TESTS_CAP_ENV, "").strip()
    if not raw:
        return None
    try:
        cap = float(raw)
    except ValueError:
        return None
    budget = int(cap - math.ceil(static_seconds) - OWNER_TESTS_MARGIN)
    return str(max(1, budget))


def _record_selection(found: Selection, kind: str, run_file: Path, pr: str) -> None:
    """Log what this stage selected — one file-level row per stage, its own run.

    `scripts/impact.py` selects test *files*, so the file-level row's `selected_nodeids` carries
    them with their rule as the reason (empty on a fallback: the whole suite ran), and `mode`
    names the route (`verify-changed:selected` or `verify-changed:fallback`) so nodeid-level
    escape scoring never reads it. A stage whose observed run never started, or whose run is not
    in the lake yet, records a `sel-…` selection id: the report shows it as *not measured* and
    never invents a join. Recording is telemetry: a failure is printed and never changes the
    gate's exit code. The shadow selection is **not** here: it answers one question about the
    tree and diff, so `_record_shadow` writes it once per run from `main()`.
    """
    mode = "verify-changed:selected" if kind == SELECTED else "verify-changed:fallback"
    try:
        from tools.test_visibility import verify_selection

        run_id = verify_selection.record(found, run_file, mode=mode, root=ROOT, pr=pr)
    except Exception as exc:  # telemetry may never fail the gate
        print(f"verify-changed: selection NOT recorded: {type(exc).__name__}: {exc}")
        return
    if run_id.startswith("sel-"):
        print(
            f"verify-changed: selection recorded · not measured (selection id {run_id})"
            f" · mode {mode} · {len(found.tests)} test file(s)"
        )
        return
    print(
        f"verify-changed: selection recorded · run {run_id} · mode {mode}"
        f" · {len(found.tests)} test file(s) joined to the run"
    )


def _record_shadow(base: str, pr: str) -> None:
    """Record the shadow selector's nodeid-level selection at `head_sha` — default on.

    The escape loop's denominator is a nodeid-level `selection_runs` row; `observe affected
    --record` writes one at the landing and this writes one on every `verify-changed` run.
    Called **once per run from `main()`**, never per stage: the shadow selector reads the tree
    and diff, so a python-plus-frontend run has one answer, and a per-stage call wrote a twin
    row (`escape_report` then counted one run as two selections). Best-effort by contract: a
    lake problem prints why and never reddens a green change.
    """
    try:
        from tools.test_visibility import verify_selection

        row = verify_selection.record_shadow(base, root=ROOT, pr=pr)
    except Exception as exc:  # telemetry may never fail the gate
        print(f"verify-changed: shadow selection NOT recorded: {type(exc).__name__}: {exc}")
        return
    print(
        f"verify-changed: shadow selection recorded · mode {row.mode}"
        f" · {row.nodeids} nodeid(s) · selection id {row.run_id}"
    )


def _run_rows(run_file: Path) -> dict[str, list[dict[str, object]]] | None:
    """Per-file test rows of the observed run this stage performed, or None when unobserved.

    The observed child publishes its run id to `run_file` and folds outcome/skip_reason rows into
    the lake; reading those rows is how the gate sees a skipped owning test instead of trusting
    pytest's counts line. None means no observed run existed (a fake runner in a unit test, or the
    frontend target, which has no observer): the receipt then says `skips not measured`.
    """
    from tools.test_visibility import lake, verify_selection

    run_id = verify_selection.run_id_from_pointer(run_file)
    if not run_id:
        return None
    conn = lake.connect(read_only=True)
    try:
        rows = conn.execute(
            "SELECT file, outcome, reason_code, skip_reason FROM test_results WHERE run_id = ?",
            [run_id],
        ).fetchall()
    finally:
        conn.close()
    grouped: dict[str, list[dict[str, object]]] = {}
    for file_name, outcome, reason_code, skip_reason in rows:
        grouped.setdefault(str(file_name or ""), []).append(
            {"outcome": outcome, "reason_code": reason_code, "skip_reason": skip_reason}
        )
    return grouped


def _audit_run(found: Selection, kind: str, run_file: Path) -> skip_guard.Audit:
    """The skip audit for one stage's observed run: its counts and any NOT MEASURED refusal."""
    try:
        rows = _run_rows(run_file)
    except Exception as exc:  # a run id exists, so unreadable rows are NOT MEASURED, not green
        return skip_guard.Audit(
            False,
            0,
            0,
            0,
            f"the observed run's test results could not be read ({type(exc).__name__}: {exc})",
        )
    if rows is None:
        return skip_guard.Audit(False, 0, 0, 0, "")
    # The selected path names its files up front. The whole-suite fallback did not, and passing
    # `expected=()` skipped the whole-file rule there; its observed files are the expected set.
    expected = tuple(found.tests) if kind == SELECTED else tuple(rows)
    return skip_guard.audit_rows(rows, expected=expected)


def _refusal_for(code: int, audit: skip_guard.Audit) -> str:
    """The refusal sentence to print for a child code, or "" when a red is a counted failure.

    A child exit 0 is audited for skips. The observer exits 2 when it saw a child exit 0 but its
    observed run is not green (a one-file selection whose only test skipped is the common shape),
    and make also collapses any failing recipe to 2: print the named NOT MEASURED sentence for
    the former, never over a counted failure.
    """
    if code == 0 or (code == 2 and audit.failed == 0):
        return audit.refusal
    return ""


def _counts(audit: skip_guard.Audit) -> str:
    """`N passed, N failed, N skipped`, or `skips not measured` when no observed run exists."""
    if not audit.measured:
        return "skips not measured"
    return f"{audit.passed} passed, {audit.failed} failed, {audit.skipped} skipped"


def _run_stage(
    found: Selection,
    kind: str,
    static_seconds: float,
    run: Runner,
    started: float,
    run_file: Path,
    pr: str,
    cache: Callable[..., Any] | None = None,
) -> int:
    """Run one selection (python or frontend): the floor on a fallback, else the selected files."""
    if kind == WHOLE_SUITE:
        why = found.fallback or "empty selection: no test reaches these files through an import"
        print(f"verify-changed: fell back to the whole suite — {why}")
        if found.cap_hit:
            cap = selector_closure.MAX_TEST_DEPTH
            print(
                f"  cap hit: {len(found.cap_hit)} file(s) sit more than {cap} import edges away"
                " and are NOT selected: " + ", ".join(found.cap_hit[:MAX_LIST])
            )
        code, seconds = _run(
            [_suite_target(found)], run, env={**_child_env(run_file), "VERIFY_FAIL_FAST": "0"}
        )
        _record_selection(found, kind, run_file, pr)
        audit = _audit_run(found, kind, run_file)
        refusal = _refusal_for(code, audit)
        if refusal:
            code = 2
        print(
            f"verify-changed: whole suite {'NOT MEASURED (skips)' if refusal else verdict(code)}"
            f" · {_counts(audit)}"
            f" · static {static_seconds:.1f} s + suite {seconds:.1f} s"
            f" = {time.monotonic() - started:.1f} s"
            f" · floor make {_suite_target(found)}"
        )
        if refusal:
            print(f"verify-changed: exit 2 — NOT MEASURED: {refusal}")
        return code
    missed = found.universe - len(found.tests)
    print(
        f"verify-changed: selected {len(found.tests)} of {found.universe} test file(s);"
        f" {missed} not selected, none of them reached from the change by"
        f" {found.rule or 'imports'}"
    )
    plan = _cache_hit(found, kind, cache)
    if plan is not None:
        _record_selection(found, kind, run_file, pr)
        print(
            f"verify-changed: cached {len(found.tests)} test file(s) · {plan.nodeids} nodeid(s)"
            f" green at sha {plan.sha[:12]} + env {plan.fingerprint[:12]} · not re-run"
            " (measured: 0 tests)"
        )
        print(
            f"verify-changed: cached green (not measured) · static {static_seconds:.1f} s"
            f" = {time.monotonic() - started:.1f} s · selection {found.command()}"
        )
        return 0
    argv = [_tests_target(found), found.files_arg()]
    timeout = _selected_timeout(static_seconds) if _tests_target(found) == "tests" else None
    bounded = selection_bounds.bounds_for(found.tests, timeout)
    if bounded.timeout is not None:
        timeout = bounded.timeout
    if timeout is not None:
        argv.append(f"TIMEOUT={timeout}")
    code, tests_seconds = _run(argv, run, env={**_child_env(run_file), **bounded.env})
    if bounded.corpus_files:
        print(f"verify-changed: {bounded.receipt(timeout)}")
    _record_selection(found, kind, run_file, pr)
    audit = _audit_run(found, kind, run_file)
    refusal = _refusal_for(code, audit)
    if refusal:
        code = 2
    # The receipt carries the cap's cost: on a green run `depth ≤ 4 dropped 40 file(s)` is the
    # difference between "this selection is the risk" and "this selection is what a bound allowed".
    print(
        f"verify-changed: {'NOT MEASURED (skips)' if refusal else verdict(code)}"
        f" · {_counts(audit)}"
        f" · static {static_seconds:.1f} s + tests {tests_seconds:.1f} s"
        f" = {time.monotonic() - started:.1f} s"
        f" · selected by {found.rule or 'imports'}"
        f" · {found.cap_cost()}"
        f" · selection {found.command()}"
    )
    if refusal:
        print(f"verify-changed: exit 2 — NOT MEASURED: {refusal}")
    return code


def main(
    argv: list[str] | None = None,
    *,
    run: Runner = subprocess.run,
    select: Selector = impact_select,
    select_fe: Selector = impact_frontend.select,
    cache: Callable[..., Any] | None = None,
) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base",
        default=None,
        metavar="REV",
        help="the ref this lane is against; default: the claim this checkout recorded, else the "
        "upstream merge-base via base_refusal.start_sha(); a branch with no upstream refuses "
        "(scripts/verdict_base.py owns the claim and prints the reason)",
    )
    parser.add_argument(
        "--pr",
        default="local",
        metavar="LABEL",
        help="the PR/label written on the recorded selection rows (default: local)",
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="print only the plan -- the test files this diff is attributable to and the one "
        "command for each -- and exit: 0 when it names one, 1 when no test is attributable",
    )
    parser.add_argument("--ci-plan", action="store_true", help="print CI install plan output")
    reconcile_cli.add_arguments(parser)
    args = parser.parse_args(argv)
    # The base is resolved, not defaulted. A guessed default named a base 1 082 commits behind
    # HEAD, so the composed gate graded 735 files of other lanes' work and called its own static
    # stage's refusal `static red`. One resolver, and it refuses in one voice. When git cannot name
    # the branch's upstream base, it refuses before any child with `pass BASE=<sha>`.
    chosen = verdict_base.resolve(args.base)
    if not chosen.ref:
        print(f"verify-changed: exit 2 — NOT MEASURED: {base_refusal.no_start()}")
        return 2
    if refusal := base_refusal.stale_guess(chosen):
        print(f"verify-changed: exit 2 — NOT MEASURED: {refusal}")
        return 2
    base = chosen.ref
    if reconcile_cli.is_scoped(args):
        return reconcile_cli.run_scoped(args, ROOT, base)
    if args.plan:
        # Only the plan, because this mode is for piping, and its first line carries the base the
        # set was scoped against. No child runs: the plan answers a question about the diff, and
        # the gate that spends the seconds is the default mode.
        return print_plan(select(ROOT, base), select_fe(ROOT, base))
    if args.ci_plan:
        print(install_plan.print_ci_plan(select(ROOT, base), select_fe(ROOT, base), route))
        return 0
    print(f"verify-changed: base {base} - {chosen.why}")
    if derive_gate.requested_mode() == "source":
        print(f"verify-changed: source mode — {derive_gate.CERTIFICATE_DEFERRAL}")
    run = derive_gate.env_runner(run, derive_gate.child_env(base))
    started = time.monotonic()

    static_code, static_seconds = _run(["verify-static-changed", f"BASE={base}"], run)
    if static_code != 0:
        print(
            f"verify-changed: static red after {static_seconds:.1f} s — "
            "the suite is not run until the static stage is green"
        )
        return static_code

    found = select(ROOT, base)
    frontend = select_fe(ROOT, base)
    seen_obligations: set[str] = set()
    for stage in (found, frontend):
        for line in obligations.explain_lines(stage.obligation_eval):
            if line not in seen_obligations:
                print(line)
                seen_obligations.add(line)
    enforced = tuple(
        dict.fromkeys(
            command
            for stage in (found, frontend)
            for command in stage.obligation_eval.enforced_for()
        )
    )
    deferred = tuple(
        dict.fromkeys(
            command for stage in (found, frontend) for command in stage.obligation_eval.checks_for()
        )
    )
    if enforced:
        check_code = _run_obligation_checks(enforced, run)
        if check_code != 0:
            tail = f"; deferred: {'; '.join(deferred)}" if deferred else ""
            print(
                f"verify-changed: derived red — exit {check_code} (the check's own code,"
                f" not make's); the suite is not run until derived checks are green{tail}"
            )
            return check_code
    stages = [(found, route(found)), (frontend, route(frontend))]
    active = [(found, kind) for found, kind in stages if kind != DOC_ONLY]
    # `not removed` is load-bearing: a branch that *only* deletes arrives with `changed == ()` (the
    # ACMR diff cannot see a removal), and treating that as a doc-only branch ran nothing and
    # printed a green -- the one shape of this gate that reports a pass it did not earn. `data`
    # joins it for the same reason: a branch that only re-derived a declared data file arrives
    # with `changed == ()` too, and its declared test is the selection, not a silent green.
    if not active:
        # A doc-only branch. The static stage *is* the whole answer for it -- it carries the two
        # doc sweeps -- and running 7 739 tests for a sentence would be the defect this target
        # exists to name. Said out loud, so the emptiness is a measurement and not an accident.
        print(
            "verify-changed: no python changed against the base — the suite is not run, and the"
            f" static stage above is the whole answer ({static_seconds:.1f} s)"
        )
        return 0
    with tempfile.TemporaryDirectory(prefix="tdt-vc-") as tmp:
        run_files = [Path(tmp) / f"run-{i}.json" for i in range(len(active))]
        codes = [
            _run_stage(found, kind, static_seconds, run, started, run_file, args.pr, cache=cache)
            for (found, kind), run_file in zip(active, run_files, strict=True)
        ]
    # One shadow row per run, after the stages: the shadow selection is a statement about the
    # tree and the diff, which a python-plus-frontend run shares — recording it per stage wrote
    # two twin rows and `escape_report` counted the run twice.
    _record_shadow(base, args.pr)
    code = next((one for one in codes if one), 0)
    # After the verdict, and only where every selection actually ran: a plan printed before the run
    # would promise files, and printing one beside a whole-suite fallback would name files that
    # were not the ones run. Same `found`, so the list is the `FILES=` the child was handed.
    if code == 0 and all(kind == SELECTED for _, kind in active):
        for found, _ in active:
            for line in plan_lines(found):
                print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
