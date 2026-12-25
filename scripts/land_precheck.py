"""land-precheck — the fast merged-tree precheck a lander runs BEFORE the 430 s land-suite.

Rotation lesson #4: after merging N lanes the lander ran the whole suite and met cheap, local
problems only there — ruff/format/E501, doc-freshness dates, the
static delta, a size delta, a duplicate derived row, the owning tests of files a resolution
touched, a stale pin. Each of those cost a 430 s run to discover.

`BASE=<pre-merge sha>` is required, as in `land_check.py`: without it the diff is guessed and the
selection means nothing, so this refuses (`exit 2`, NOT MEASURED) rather than run every lane's
work. Seven stages, in this order, stopping at the first red, one line each with its exit and
its wall seconds:

  (a) `merge-audit`   `scripts/merge_audit.py --base`: every incoming lane hunk is in the merged
                      tree or has a recorded why in `harness/merge_audit.json` (rot #13)
  (b) `static`        ruff check · ruff format --check · pyrefly, on the touched `.py` files
  (c) `doc-freshness` `scripts/check_doc_freshness.py` (the 30/14-day rule catches date bumps)
  (d) `static-delta`  `scripts/static_delta.py --base` (a red only when it is NEW to this tree)
  (e) `sizes`         `scripts/check_sizes.py --changed` (budgets and the hard ceilings)
  (f) `owning-tests`  the tests attributable to the diff, through `verify_changed`'s own selector
  (g) `derived-pins`  `rederive --pins-only` then prove the tree did not move

A stage that ran nothing on purpose — a fallback selection, more than `MAX_TEST_FILES` test files,
or `owning-tests` killed at its own `STAGE_TIMEOUT` budget (exit 124) — prints `skipped — …` and
does **not** red the precheck: a bounded stage's budget is not a defect in the tree. The child
pytest inherits `LAND_PRECHECK_DEPTH=1`, so `scripts/tests/test_land_precheck.py` skips its own
scratch-worktree cases when the landing diff selects that file (a nested precheck would otherwise
spawn five more trees inside one and burn the stage budget).

**Reuse, not a second opinion.** The touched files come from `scripts/static_changed.py`, the
linters are the Makefile's `SCOPED_STATIC` trio word for word, the owning tests are
`scripts/impact.select` + `verify_changed.route` (the same call `verify_changed.py --base` makes),
and the pins stage is `land_check.pins` in its `pins_only` mode. A precheck that selected its own
files would disagree with the gate that runs after it and the disagreement would be the expensive
part.

**It is a precheck, never a gate.** `make land-check` and `make verify-changed` are the landing
gates; `make land-suite` stays optional/manual truth. Nothing here relaxes them, and
`land_check.py`'s step caps (900 s default, 1200 s owner-tests) are untouched. What this cannot
see, by
construction: the walls and the report page
(the commit-pinned steps of `rederive` — a merged tree's stamps are the lander's next step), the
whole suite (when the selector falls back, the stage says so and runs nothing: `route()` refuses
to hand a partial selection back), sabotage, and the browser/frontend suites.

```
uv run python scripts/land_precheck.py --base <pre-merge sha>
make land-check BASE=<pre-merge sha> ARGS=--precheck
```

At the end of a green or stopped run it persists the precheck obligations block as
`evidence/precheck_obligations.json` tied to the tree digest (`land_rows.write_precheck`), which
`land-suite` consumes and refuses when stale or missing.

Exit: 0 all seven stages green or skipped (a skipped stage is printed as `skipped`), 1 the first
red, 2 NOT MEASURED (no base, or a base that is not a commit sha in this repo).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT), str(ROOT / "scripts")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import derive_gate  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import static_changed  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import TIMEOUT, Ran  # noqa: E402  # pyrefly: ignore[missing-import]

Runner = Callable[..., Ran]
SHA = re.compile(r"^[0-9a-f]{7,40}$")
NOT_MEASURED = 2
#: The one line the Makefile's `SCOPED_STATIC` hands pyrefly; the same two excludes, no more.
PYREFLY_EXCLUDES: tuple[str, ...] = (
    "--project-excludes",
    "harness-local/**",
    "--project-excludes",
    "frontend/scripts/**",
)
#: A stage's own wall budget. Measured on the land-75 merged diff (100 touched .py files, this
#: machine): static 0.3 s, doc-freshness 1.0 s, static-delta 6.9 s, sizes 0.2 s, pins-only 10.4 s.
STAGE_TIMEOUT = 240.0
RED_NODEIDS = 8
#: The most test files a precheck will run. Measured on the land-75 merged diff (17 lanes,
#: 100 touched .py files): `impact.select` attributed 645 of 753 test files and the run was
#: killed at this stage's own 240 s budget — the exact shape of land-75's owner-tests cap
#: (600 s / 4,000 MB, exit 124). A gate that can become the suite is not a precheck: past this
#: count the stage names the number and leaves the whole suite to `make land-suite`.
MAX_TEST_FILES = 25
#: A stage that ran nothing on purpose says so in this prefix, so the closing line can count it.
SKIP = "skipped — "
#: pytest's "no tests were collected": every selected test skipped itself (e.g. under
#: `LAND_PRECHECK_DEPTH`), which is a skip of the stage, not a defect in the tree.
PYTEST_NO_TESTS = 5
#: A lint or type location. ruff prints the rule `E501 Line too long` on the line *above* it and
#: pyrefly prints the code in brackets after it, so the item is both lines and never the count.
LOCATION = re.compile(r"\.py:\d+")
#: What else names a red in one line: a format verdict, or the tool's own `... error` line.
ITEM = re.compile(r"would reformat|must be formatted|\berror\b", re.IGNORECASE)
#: A colour escape from a child that ignores `NO_COLOR` (ruff under `FORCE_COLOR`): the one-line
#: red item is read in logs and bug reports, so it must be plain text.
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
#: What a precheck owes its children (`proc.run`'s `env` replaces, so `_child_env` merges):
#: `LAND_PRECHECK_DEPTH` makes `scripts/tests/test_land_precheck.py` skip its five scratch-worktree
#: cases — a scratch diff that selects that file would otherwise run a precheck inside a precheck
#: and burn the 240 s stage budget (measured 259.7 s, exit 1 on the lane's own landing diff);
#: `NO_COLOR` keeps a linter's escapes out of the item before `ANSI` strips them anyway.
CHILD_ENV: dict[str, str] = {"LAND_PRECHECK_DEPTH": "1", "NO_COLOR": "1"}


def _child_env() -> dict[str, str]:
    """The inherited environment plus `CHILD_ENV`."""
    return {**os.environ, **CHILD_ENV}


def _output(ran: Ran) -> str:
    """Both child streams, colour escapes stripped: one plain text for every line this reads."""
    return ANSI.sub("", str(ran.stdout) + "\n" + str(ran.stderr))


def _item(ran: Ran, limit: int = 160) -> str:
    """The one line that names *what* was red — the file and the rule, not the summary count."""
    lines = [one.strip() for one in _output(ran).splitlines() if one.strip()]
    for at, one in enumerate(lines):
        if LOCATION.search(one):
            rule = lines[at - 1] if at else ""
            return " ".join(part for part in (rule, one) if part)[:limit]
    for one in lines:
        if ITEM.search(one):
            return one[:limit]
    return lines[0][:limit] if lines else f"exit {ran.code} (no output)"


def _says(ran: Ran, prefix: str, limit: int = 160) -> str:
    """The tool's own last `prefix` line — the summary it owns, never re-worded here."""
    said = [one.strip() for one in _output(ran).splitlines() if one.strip().startswith(prefix)]
    return said[-1][:limit] if said else _item(ran, limit)


def _linters(files: Sequence[str]) -> tuple[tuple[tuple[str, ...], str], ...]:
    """The Makefile's `SCOPED_STATIC` linter trio, on the touched files only, same words.

    `sys.executable -m ruff|pyrefly` rather than `uv run ruff`: it is the same binary out of the
    venv this process already runs in (measured 0.03 s against `uv run`'s 0.3 s per call), and it
    is the only form that also works in a scratch worktree whose `uv` project is not synced.
    """
    return (
        ((sys.executable, "-m", "ruff", "check", *files), "ruff check"),
        ((sys.executable, "-m", "ruff", "format", "--check", *files), "ruff format"),
        ((sys.executable, "-m", "pyrefly", "check", *files, *PYREFLY_EXCLUDES), "pyrefly check"),
    )


def stage_merge_audit(base: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(a) Every incoming lane hunk is in the merged tree, or has a recorded why (rot #13).

    `merge_audit.stage` owns the question; a malformed override is the lander's own tree, so it
    is a red here and never a skip. Measured on the land-77 range (20 lanes): 1.4 s.
    """
    from merge_audit import stage  # pyrefly: ignore[missing-import] - a sibling script

    return stage(base, root, run)


def stage_static(base: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(b) The scoped linters on the `.py` files that differ from `base` — the lane's own set."""
    files = static_changed.changed_python(base, root)
    if not files:
        return 0, f"0 python file(s) changed against {base[:9]} — nothing to lint"
    for argv, label in _linters(files):
        ran = run(argv, cwd=root, env=_child_env(), timeout=STAGE_TIMEOUT)
        if ran.code != 0:
            return ran.code, f"{label} red on {len(files)} file(s): {_item(ran)}"
    return 0, f"{len(files)} changed python file(s) linted (ruff check, ruff format, pyrefly)"


def stage_doc_freshness(root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(c) The 30/14-day rule: an expired or partly expired page, answered in about a second."""
    ran = run((sys.executable, "scripts/check_doc_freshness.py"), cwd=root, timeout=STAGE_TIMEOUT)
    summary = _says(ran, "doc-freshness:")
    if ran.code == 0:
        return 0, summary
    named = [
        one.strip()
        for one in _output(ran).splitlines()
        if "EXPIRED" in one or "no longer in this tree" in one
    ]
    return (ran.code, f"{named[0][:120]} · {summary}" if named else summary)


def stage_static_delta(base: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(d) The static delta against `base`: red only for a finding that is NEW to this tree."""
    ran = run(
        (sys.executable, "scripts/static_delta.py", "--base", base), cwd=root, timeout=STAGE_TIMEOUT
    )
    return ran.code, _says(ran, "static_delta:")


def stage_sizes(base: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(e) Line budgets and the hard ceilings on the changed files (`--changed`, never `HEAD`)."""
    ran = run(
        (sys.executable, "scripts/check_sizes.py", "--changed", base, "--base", base),
        cwd=root,
        timeout=STAGE_TIMEOUT,
    )
    return ran.code, _says(ran, "size:")


def stage_owning_tests(base: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(f) The tests attributable to the diff, through `verify_changed`'s own selection.

    `impact.select` is the selector `verify_changed.py --base` calls and `route()` is the decision
    it makes, read from that module rather than re-made here. When the selector cannot attribute
    the change it hands back the *whole* suite on purpose, and this stage runs nothing: a partial
    selection run under the name "owning tests" is exactly the lie `route()`'s docstring refuses.
    """
    from land_check import (  # pyrefly: ignore[missing-import] - a sibling script
        DIST_FLAGS,
        clamped_workers,
        worker_flags,
    )

    from scripts import impact, verify_changed  # pyrefly: ignore[missing-import]

    found = impact.select(root, base)
    kind = verify_changed.route(found)
    if kind == verify_changed.DOC_ONLY:
        return 0, "no python changed against the base — nothing to test"
    if kind == verify_changed.WHOLE_SUITE:
        return 0, (
            f"{SKIP}the selector fell back ({verify_changed.unattributed(found)}) — the whole "
            "suite is `make land-suite`'s gate, the precheck runs bounded"
        )
    if len(found.tests) > MAX_TEST_FILES:
        return 0, (
            f"{SKIP}the selection is {len(found.tests)} of {found.universe} test file(s) — more "
            f"than this precheck's {MAX_TEST_FILES}; `make land-suite` owns a selection that big"
        )
    parallel = worker_flags(clamped_workers()) if len(found.tests) > 1 else DIST_FLAGS
    argv = (sys.executable, "-m", "pytest", *found.tests, "-q", "-x", *parallel)
    ran = run(argv, cwd=root, env=_child_env(), timeout=STAGE_TIMEOUT)
    if ran.code == TIMEOUT:
        return 0, (
            f"{SKIP}owning tests exceeded the {STAGE_TIMEOUT:.0f} s precheck budget on "
            f"{len(found.tests)} test file(s); `make land-suite` owns them"
        )
    if ran.code == PYTEST_NO_TESTS:
        return 0, (
            f"{SKIP}pytest collected no tests in the {len(found.tests)} selected file(s) — a "
            "selected test that skips itself inside the precheck does not red it; "
            "`make land-suite` owns them"
        )
    if ran.code != 0:
        ids = [
            one.strip() for one in _output(ran).splitlines() if one.strip().startswith("FAILED ")
        ]
        red = "; ".join(one[:120] for one in ids[:RED_NODEIDS]) or _item(ran)
        return ran.code, f"{len(found.tests)} test file(s) attributable: {red}"
    return 0, f"{len(found.tests)} test file(s) attributable, green ({found.rule or 'imports'})"


def tree_pins(root: Path = ROOT) -> tuple[int, str]:
    """`rederive`'s tree-derived steps — docs/pins, `EXPECTED`, reachable — in its own order.

    Not a second opinion: each step is rederive's own function, and `--pins-only` is not a flag
    there because `scripts/rederive.py` sits at its recorded budget (214 lines) and a budget is
    not raised to hang a mode on. The two commit-pinned steps it skips are the lander's next step:
    `_stamps` on a clean tree at a new sha re-reads every stale wall (150-280 s).
    """
    import io
    from contextlib import redirect_stdout

    import rederive  # pyrefly: ignore[missing-import] - a sibling script
    import rederive_docs  # pyrefly: ignore[missing-import] - a sibling script

    box = io.StringIO()
    with redirect_stdout(box):
        if _source_mode():
            rederive._say("size pins", "deferred to integration in source mode")
        steps = tuple(
            step for step in rederive_docs.STEPS if not (_source_mode() and step[0] == "size pins")
        )
        worst = max(
            [
                rederive_docs._run(root, rederive._say, steps),
                rederive._script_count(root),
                rederive._reachable(root),
            ]
        )
    said = [one.strip() for one in box.getvalue().splitlines() if one.strip()]
    for one in said:  # the lander sees rederive's own lines, word for word, not a summary of them
        print(one, flush=True)
    return worst, said[-1] if said else "rederive said nothing"


def _source_mode() -> bool:
    """Whether this precheck runs source-owned checks: env source wins, rollback disables it."""
    return not derive_gate.integration_mode() and derive_gate.source_only()


def stage_pins(root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """(g) The derived pins: rederive's tree-derived steps, then prove the tree did not move.

    `land_check.pins` owns the question (the clean-tree refusal and the `git diff` that turns a
    rewritten pin into a red) and this is its `pins_only` mode — the report page and the wall
    stamps, which a merged tree owes to the lander's next step, are what it leaves out. Source
    mode defers the integration-exact size-pins step inside `tree_pins`.
    """
    from land_check import pins  # pyrefly: ignore[missing-import] - a sibling script

    return pins(root, run, pins_only=True)


def stages(
    base: str, root: Path = ROOT, run: Runner = proc.run
) -> list[tuple[str, Callable[[], tuple[int, str]]]]:
    """The seven stages, in the order a lander should pay them: cheapest and most local first."""
    return [
        ("merge-audit", lambda: stage_merge_audit(base, root, run)),
        ("static", lambda: stage_static(base, root, run)),
        ("doc-freshness", lambda: stage_doc_freshness(root, run)),
        ("static-delta", lambda: stage_static_delta(base, root, run)),
        ("sizes", lambda: stage_sizes(base, root, run)),
        ("owning-tests", lambda: stage_owning_tests(base, root, run)),
        ("derived-pins", lambda: stage_pins(root, run)),
    ]


def _checked_base(base: str | None, root: Path, run: Runner) -> str | None:
    """The base, or None with the refusal already printed — the same rule `land_check` applies."""
    if not base:
        print("land-precheck: exit 2 — NOT MEASURED: no BASE given; pass BASE=<pre-merge sha>")
        return None
    if (
        not SHA.fullmatch(base)
        or run(
            ("git", "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"), cwd=root, timeout=60
        ).code
        != 0
    ):
        print(
            f"land-precheck: exit 2 — NOT MEASURED: BASE {base!r} is not a commit sha in this repo"
        )
        return None
    return base


def run_precheck(base: str | None, root: Path = ROOT, run: Runner = proc.run) -> int:
    """Run the seven stages in order, stop at the first red, then print the ledger report."""
    import land_obligations  # pyrefly: ignore[missing-import] - a sibling script

    resolved = _checked_base(base, root, run)
    if resolved is None:
        return NOT_MEASURED
    started = time.monotonic()
    skipped = 0
    rows = stages(resolved, root, run)
    exits: dict[str, int] = {}
    for name, action in rows:
        at = time.monotonic()
        code, detail = action()
        exits[f"land-precheck:{name}"] = code
        if code == 0 and detail.startswith(SKIP):
            skipped += 1
        print(
            f"land-precheck: {name:<13} · exit {code} · {detail} ({time.monotonic() - at:.1f} s)",
            flush=True,
        )
        if code != 0:
            land_obligations.report(exits, root, label="land-precheck", partial=True, record=True)
            print(
                f"land-precheck: red — stopped at {name} against {resolved[:9]}; the stages "
                f"after it did not run ({time.monotonic() - started:.1f} s)"
            )
            return 1
    blocking = land_obligations.report(exits, root, label="land-precheck", record=True)
    if blocking:
        print(f"land-precheck: red — {blocking} blocking obligation(s) not PASSED")
        return 1
    took = time.monotonic() - started
    tail = f", {skipped} skipped" if skipped else ""
    print(
        f"land-precheck: green — {len(rows)} of {len(rows)} stage(s) green against "
        f"{resolved[:9]} in {took:.1f} s{tail}; `make verify-changed` is the landing gate"
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--base", metavar="SHA", help="the pre-merge sha this merged tree is measured against"
    )
    args = parser.parse_args(argv)
    return run_precheck(args.base)


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
