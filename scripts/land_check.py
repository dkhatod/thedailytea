"""The landing floor: one command that runs the existing verbs in order, and a suite receipt.

`make land-check BASE=<sha>` is what a lander runs at the merged tip (or before the merge): it
sequences the verbs the tree already owns -- `tip_stamps.py --signal` (the same HEAD-stamp signal
`make verify-changed` runs first; it grades the committed certificate at `HEAD`, not the worktree
copy), `verify_changed.py` (the owner tests by the diff), the parity trio,
`check_sizes.py --changed <base> --base <base>`, the static delta, the pins re-derived from this
tree, and `make tip-audit ARGS=--require-tip` -- and prints one line per step with its exit code. Exit 0
only when every step is green; exit 2 "NOT MEASURED" when `BASE` is missing or is not a sha,
because a base guessed from a stale claim is the failure `verify_changed.py` already refuses.

`make land-suite` (`--suite`) is the full `scripts/tests` run on a **clean tree**, recorded as
`evidence/suite_green.json`: `{digest, sha, passed, failed, skipped, xfail, tests, seconds, workers, run, when}`
where `digest` is sha256 over the sorted `git ls-files -s` lines (mode, blob sha1, path) with the
receipt file itself excluded. Committing only the receipt therefore leaves the digest identical:
the receipt names the tree's content, not the commit date or the receipt's own existence. The suite runs through the observer (`observe run land-suite -- <pytest argv>`): its `runs` row and
`test_results` rows land in the lake and the receipt's counts are read back from that row; `BASE=<tip>`
also records the landing's nodeid-level shadow selection (`observe affected --record`) at this tree's
head sha before the suite so `make escape-rate` can join the two. A failing suite writes no receipt at
all, and a dirty tree is refused with exit 2 before pytest is started. `tip_audit.py` reads the receipt and recomputes the digest; that check is `suite_green`
and lives here because this module owns the receipt's shape and digest rule.

The suite runs in parallel through xdist: `-n auto --dist loadfile -p no:randomly` (one owner,
`suite_argv`, also used by `scripts/known_reds.py`'s nightly `scripts-tests`). `LAND_SUITE_WORKERS`
caps the width (`auto` default, `logical`, or a positive whole number; anything else is refused
with exit 2 before pytest starts). `-n auto` still obeys the root `conftest.py` capacity-profile
clamp (`max_njobs`), and `workers` in the receipt records the knob's value, not the resolved width.

`--lane <lane>` (`make land-check BASE=<sha> LANE=<lane>`, or `ARGS='--lane <lane>'`) adds the
review-verdict rule in front of the seven stages: a diff that touches code (not docs/config only)
needs `harness-local/agent-workflow/reviews/<lane>.json` with a landable verdict and
`blockers: []`, read through `scripts/review_verdict.py` (the validator that already owns the
shape). A workflow YAML under `.github/workflows/` is code too: a change there moves the gate
itself, so it owes a verdict like a script. The file is untracked and local, so a missing one is
exit 2 NOT MEASURED; the default path (no `--lane`) never asks for it and CI never passes it.

**A skipped test is not automatically a pass.** Rot #9 (review-edition-api-leak-1) found
`make verify-changed` exit 0 green with 19 selected DB tests skipped because `TEST_DATABASE_URL`
was unset. Both stages here inherit the same rule (`scripts/skip_guard.py`): `owner-tests` runs
`verify_changed.py`, which now exits 2 NOT MEASURED naming the skipped file, reason and missing
env (and `_summary` prints that refusal line rather than a green counts line); `land-suite`
refuses (exit 2, no receipt) when a junit `<skipped>` message names a required environment
variable, while whole-file private-material guards stay green-allowed.

`worker_flags` and `clamped_workers` are the one owner of the xdist flags and that clamp:
`suite_argv` passes the knob text through, and `scripts/tests_cmd.py`'s selected run states the
clamped width in its argv (`-n 2` laptop-shared, `-n 4` laptop-solo, `-n auto` on `ci`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT),):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import review_verdict  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.capacity_profile import clamp_workers, load_profile  # noqa: E402
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from land_rows import published_run_id, run_row, skip_refusal  # noqa: E402  # pyrefly: ignore[missing-import]
from verdict_sources import sizes_argv  # noqa: E402  # pyrefly: ignore[missing-import]

RECEIPT = "evidence/suite_green.json"
JUNIT = ".cache/land_suite_junit.xml"
#: The observer stage the landing's truth run records (`escape_scoring.TRUTH_STAGE`).
STAGE = "land-suite"
#: This tree's observer CLI (`harness/bin/observe`): the one owner of `observe run` and
#: `observe affected --record`.
OBSERVE = ROOT / "harness" / "bin" / "observe"
#: The caller-chosen run-id sink `observe run` writes its own id to (`pointers.RUN_ID_OUT_ENV`).
RUN_ID_OUT_ENV = "TDTOBS_RUN_ID_OUT"
WORKERS_ENV = "LAND_SUITE_WORKERS"
DEFAULT_WORKERS = "auto"
#: The one spelling of the parallel pytest flags beside the width: `--dist loadfile` keeps one
#: test file's tests on one worker (a module fixture is built once), and `-p no:randomly` is the
#: repo's standard guard so a ratchet's frozen verdict cannot flip on test ordering.
DIST_FLAGS: tuple[str, ...] = ("--dist", "loadfile", "-p", "no:randomly")
SHA = re.compile(r"^[0-9a-f]{7,40}$")

#: Where the blind review's verdict file lives (docs/harness/REVIEW.md): untracked and local, one
#: JSON per lane, named by the lane's branch without its `lane/` prefix.
REVIEWS = Path("harness-local/agent-workflow/reviews")
#: What counts as code for the review-verdict rule. A diff of docs, config (json/toml/yaml/md) and
#: evidence owes no verdict; anything a reader runs does. A GitHub Actions workflow is the gate
#: itself, so `.github/workflows/*.yml` is code even though it is YAML; the linter and harness
#: configs and the API schema stay config (a contract change, not a gate change).
CODE_SUFFIXES = (
    ".py",
    ".pyi",
    ".ts",
    ".tsx",
    ".js",
    ".mjs",
    ".cjs",
    ".svelte",
    ".css",
    ".html",
    ".sh",
    ".sql",
    ".j2",
    ".jinja",
)
CODE_NAMES = ("Makefile", "Dockerfile")
CODE_PATTERNS = (re.compile(r"^\.github/workflows/[^/]+\.ya?ml$"),)

Runner = Callable[..., Ran]
NOT_MEASURED = 2


class SuiteConfigError(ValueError):
    """The suite worker knob is not a width xdist can run."""


def suite_workers(value: str | None = None) -> str:
    """The width knob: `auto` by default, `logical`, or a positive whole number."""
    raw = (os.environ.get(WORKERS_ENV, DEFAULT_WORKERS) if value is None else value).strip()
    if not raw:
        return DEFAULT_WORKERS
    if raw in {"auto", "logical"}:
        return raw
    if raw.isdigit() and int(raw) >= 1:
        return str(int(raw))
    raise SuiteConfigError(
        f"{WORKERS_ENV} must be 'auto', 'logical' or a positive whole number; got {raw!r}"
    )


def worker_flags(width: str) -> tuple[str, ...]:
    """The parallel pytest flags: `-n <width> --dist loadfile -p no:randomly`, one owner.

    The full suite (`suite_argv`) and the selected path (`scripts/tests_cmd.py`'s child) both name
    these flags through this function, so the two paths cannot drift apart (`-p no:randomly` is
    the repo's standard guard: a ratchet reads a set, and a frozen test whose verdict depended on
    which test ran before it would flip between nights, measured 16 Dec).
    """
    return ("-n", width, *DIST_FLAGS)


def clamped_workers(workers: str | None = None) -> str:
    """The `-n` width a parallel run gets: the `LAND_SUITE_WORKERS` knob at the profile clamp.

    The root `conftest.py` clamps `pytest -n` at the profile's `max_njobs` after the child starts,
    but a selected run also states the width in its argv -- so a run whose rootdir has no root
    `conftest.py` is still bounded, and the observer's binding records the width it ran at. The
    rungs: `laptop-shared` 2, `laptop-solo` 4, and `ci` names no width, so the knob is kept as
    asked (`auto` stays `auto`: xdist's own one-per-core). An explicit count is clamped by
    `capacity_profile.clamp_workers`, the same owner the pytest hook uses.
    """
    knob = suite_workers(workers)
    profile = load_profile()
    if knob in {"auto", "logical"}:
        return str(profile.width) if profile.width is not None else knob
    return str(clamp_workers(int(knob), profile)[0])


def suite_argv(
    python: str,
    junit: Path | str | None = None,
    *,
    tests: str = "scripts/tests",
    workers: str | None = None,
) -> tuple[str, ...]:
    """The one parallel `scripts/tests` argv the landing floor and the nightly ratchet share.

    The knob text is passed through (`-n auto` by default) because `workers` in the receipt
    records the knob; `conftest.py` clamps the width at the profile rung, and `clamped_workers` is
    the same clamp resolved to a number when a caller wants the width in the argv. `junit=None`
    omits `--junitxml`: the observed truth run refuses a caller-supplied one, and its counts come
    from the run row instead.
    """
    argv = (
        python,
        "-m",
        "pytest",
        tests,
        "-q",
        *worker_flags(suite_workers(workers)),
    )
    return argv if junit is None else (*argv, f"--junitxml={junit}")


def git(root: Path, *args: str, run: Runner = proc.run) -> Ran:
    """One git question through the repo's one subprocess seam."""
    return run(("git", *args), cwd=root, timeout=60)


def dirty(root: Path = ROOT, run: Runner = proc.run) -> bool:
    """Whether the tree has any staged, unstaged or untracked change."""
    ran = git(root, "status", "--porcelain", run=run)
    return ran.code != 0 or bool(ran.stdout.strip())


def tree_digest(root: Path = ROOT, run: Runner = proc.run) -> str:
    """sha256 over the sorted `git ls-files -s` lines, minus the receipt file's own line.

    Content-addressed, not date- or sha-addressed: committing the receipt changes HEAD and adds
    one tracked line, and both are dropped from the digest on purpose, so the tree the receipt
    certified is the tree this recomputes at.
    """
    ran = git(root, "ls-files", "-s", run=run)
    if ran.code != 0:
        return ""
    lines = []
    for line in ran.stdout.splitlines():
        _meta, _, path = line.partition("\t")
        if line.strip() and path != RECEIPT:
            lines.append(line)
    return hashlib.sha256("\n".join(sorted(lines)).encode()).hexdigest()


def head_sha(root: Path = ROOT, run: Runner = proc.run) -> str:
    """The full commit sha of this tree, or empty when git cannot answer."""
    ran = git(root, "rev-parse", "HEAD", run=run)
    return ran.stdout.strip() if ran.code == 0 else ""


def suite_green(audit, root: Path = ROOT, run: Runner = proc.run) -> None:
    """One tip-audit finding: the receipt must be green at this clean tree.

    Three mechanisms guard different failures: the digest catches a clean tree whose committed
    content moved since the receipt; `dirty(root)` catches an unstaged or untracked edit the
    index digest cannot see; and the receipt's own counts require `failed == 0` and `passed > 0`
    so a hand-edited or empty receipt cannot read green. A digest compare over the tracked tree
    is local -- no wall, no declared input set -- so it adds nothing to any wall's input
    closure and `make walls-refresh` never has to re-read it.
    """
    subject = "suite green at this tree"
    path = root / RECEIPT
    if not path.is_file():
        audit.red(
            "suite",
            subject,
            f"no {RECEIPT} receipt: run `make land-suite` on a clean tree at this tree",
        )
        return
    try:
        receipt = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        audit.red("suite", subject, f"{RECEIPT} unreadable ({exc}): run `make land-suite`")
        return
    got = tree_digest(root, run)
    passed = receipt.get("passed", 0) if isinstance(receipt, dict) else 0
    failed = receipt.get("failed") if isinstance(receipt, dict) else None
    counts_green = failed == 0 and isinstance(passed, int) and not isinstance(passed, bool)
    counts_green = counts_green and passed > 0
    if not isinstance(receipt, dict) or not receipt.get("digest"):
        audit.red("suite", subject, f"{RECEIPT} names no digest: run `make land-suite`")
    elif receipt.get("digest") != got:
        sha = str(receipt.get("sha") or "?")[:12]
        audit.red(
            "suite",
            subject,
            f"{RECEIPT} is stale (read at sha {sha}): the tree moved since --"
            " run `make land-suite` on a clean tree at this tree",
        )
    elif dirty(root, run):
        audit.red(
            "suite",
            subject,
            f"{RECEIPT} names a clean tree but this tree is dirty: commit, then run"
            " `make land-suite`",
        )
    elif not counts_green:
        audit.red(
            "suite",
            subject,
            f"{RECEIPT} is not green (passed {passed!r}, failed {failed!r}):"
            " run `make land-suite` on a clean tree",
        )
    else:
        audit.ok("suite", subject)


def _summary(kind: str, ran: Ran) -> str:
    """The one line that says what a step reported, never the whole child log."""
    lines = [line.strip() for line in (ran.stdout + "\n" + ran.stderr).splitlines()]
    lines = [line for line in lines if line]
    patterns = {
        "owner-tests": (
            r"^tests: (?:\d+ passed|counts not recorded)|^verify-changed: selected \d+ of \d+"
            r"|no python changed|whole suite|verify-changed: base"
            r"|^verify-changed: exit 2 — NOT MEASURED"
        ),
        "wall-signal": r"^wall-signal: ",
        "parity": r"\d+ (?:passed|failed)",
        "sizes": r"changed file\(s\) checked|over budget|green",
        "static-delta": r"static-delta|failing|introduced",
        "tip-audit": r"^tip-audit: ",
    }
    found = [line for line in lines if re.search(patterns.get(kind, r"."), line)]
    picked = found[-1] if found else (lines[-1] if lines else "no output")
    return picked[:160]


def _step(kind: str, argv: Sequence[str], root: Path, run: Runner, timeout: float = 900):
    started = time.monotonic()
    ran = run(tuple(argv), cwd=root, timeout=timeout)
    detail = f"{_summary(kind, ran)} ({time.monotonic() - started:.1f} s)"
    if ran.code != 0:
        ids = _red_nodeids(ran.stdout + "\n" + ran.stderr)
        detail += "".join(f"\n  red: {one}" for one in ids)
    return ran, detail


def pins(root: Path = ROOT, run: Runner = proc.run, pins_only: bool = False) -> tuple[int, str]:
    """Re-derive the pins and prove the tree did not move: a stale pin is rewritten and red.

    `pins_only` is `scripts/land_precheck.py`'s mode: the tree-derived pins (census, `EXPECTED`,
    reachable) without `rederive`'s two commit-pinned steps (the report page and the wall stamps),
    which a merged tree owes to the lander's next step and which cost 150-280 s here. The gate's
    own call is unchanged and still the full re-derivation.

    The tree must be clean before `rederive.py` runs: a re-derivation committed mid-dirty would
    fold a lane's uncommitted edit into a pin. On a clean tree an idempotent re-derive leaves the
    bytes identical (exit 0); a stale pin is rewritten and `git diff` names the files, which the
    lane commits.
    """
    if dirty(root, run):
        return 1, "tree is dirty — commit first, then re-derive the pins"
    code, said = 0, ""
    if pins_only:
        # `scripts/rederive.py` is at its recorded budget, so the mode lives in the caller that
        # asked for it: `land_precheck.tree_pins` calls rederive's own three tree-derived steps.
        import land_precheck  # pyrefly: ignore[missing-import] - a sibling script

        code, said = land_precheck.tree_pins(root)
    else:
        ran = run((sys.executable, "scripts/rederive.py"), cwd=root, timeout=600)
        code = ran.code
        if code != 0:
            tail = (str(ran.stdout) + "\n" + str(ran.stderr)).strip().splitlines()
            said = tail[-1][:160] if tail else f"rederive exited {code}"
    # The diff is read before the exit code: a pin the run rewrote is the answer a lander can act
    # on (the file, named), and a hand-decision refusal is the same run's second half.
    diff = git(root, "diff", "--name-only", run=run)
    moved = [one for one in str(diff.stdout).splitlines() if one.strip()]
    if moved:
        return 1, f"stale pin(s) rewritten ({', '.join(moved)}) — commit the re-derivation"
    if code != 0:
        return code, said or f"rederive's tree-derived pins exited {code}"
    mode = " --pins-only" if pins_only else ""
    return 0, f"pins match this tree (rederive{mode} byte-identical)"


def is_code(path: str) -> bool:
    """Whether a changed path owes a review verdict: code, not docs/config/evidence."""
    return (
        path.endswith(CODE_SUFFIXES)
        or Path(path).name in CODE_NAMES
        or any(pattern.match(path) for pattern in CODE_PATTERNS)
    )


def lane_stem(lane: str) -> str:
    """`lane/x` or `x` -> `x`: the verdict file's stem, or empty for a name that escapes the dir."""
    stem = lane.removeprefix("lane/")
    if not stem or "/" in stem or "\\" in stem or ".." in stem:
        return ""
    return stem


def review_gate(base: str, lane: str, root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """A code diff needs a landable blind-review verdict; docs/config only owes none.

    The verdict file is `harness-local/agent-workflow/reviews/<lane>.json` -- untracked and local,
    so a missing one is exit 2 NOT MEASURED (the same convention `review_verdict.py` uses), a
    refusal from the validator is exit 1, and a diff with no code path passes without asking.
    """
    stem = lane_stem(lane)
    if not stem:
        return NOT_MEASURED, f"NOT MEASURED: {lane!r} is not a lane name (one path segment)"
    ran = git(root, "diff", "--name-only", f"{base}..HEAD", run=run)
    if ran.code != 0:
        return NOT_MEASURED, f"NOT MEASURED: git diff against {base} failed (exit {ran.code})"
    code = [one for one in ran.stdout.splitlines() if one.strip() and is_code(one)]
    if not code:
        return 0, "no code path in the diff — no verdict owed"
    rel = REVIEWS / f"{stem}.json"
    try:
        data = review_verdict.load(root / rel)
        return 0, review_verdict.check(data)
    except FileNotFoundError:
        return NOT_MEASURED, (
            f"NOT MEASURED: {len(code)} code path(s) in the diff and no {rel}: the reviewer "
            "writes it (docs/harness/REVIEW.md)"
        )
    except review_verdict.Refused as refused:
        return 1, f"{rel}: {refused.reason}"


def run_checks(
    base: str | None,
    root: Path = ROOT,
    run: Runner = proc.run,
    lane: str | None = None,
) -> int:
    """Sequence the existing verbs, print one line per step, and return the verdict."""
    if not base:
        print("land-check: exit 2 — NOT MEASURED: no BASE given; pass BASE=<sha>")
        return NOT_MEASURED
    if (
        not SHA.fullmatch(base)
        or git(root, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}", run=run).code != 0
    ):
        print(f"land-check: exit 2 — NOT MEASURED: BASE {base!r} is not a commit sha in this repo")
        return NOT_MEASURED
    if lane is not None:
        # Cheap refusal first: the seven stages cost minutes, and a missing or blocked verdict is
        # answered in one git call. The seven steps did not run, so say that rather than "0 of 7".
        code, detail = review_gate(base, lane, root, run)
        print(f"land-check: {'review':<12} · exit {code} · {detail}", flush=True)
        if code != 0:
            print(f"land-check: red — review refused against {base}; the seven stages did not run")
            return code
    python = sys.executable
    steps: list[tuple[str, Callable[[], tuple[int, str]]]] = [
        (
            "wall-signal",
            lambda: _code_summary(
                _step("wall-signal", (python, "scripts/tip_stamps.py", "--signal"), root, run)
            ),
        ),
        (
            "owner-tests",
            lambda: _code_summary(
                _step(
                    "owner-tests", (python, "scripts/verify_changed.py", "--base", base), root, run
                )
            ),
        ),
        (
            "parity trio",
            lambda: _code_summary(
                _step(
                    "parity",
                    (
                        python,
                        "-m",
                        "pytest",
                        "scripts/tests/test_static_argv_parity.py",
                        "harness/tests/test_selftest.py",
                        "harness/tests/test_primitive_duplication.py",
                        "-q",
                    ),
                    root,
                    run,
                    timeout=600,
                )
            ),
        ),
        (
            "sizes",
            lambda: _code_summary(_step("sizes", (python, *sizes_argv(base)), root, run)),
        ),
        (
            "static delta",
            lambda: _code_summary(
                _step(
                    "static-delta",
                    (python, "scripts/static_delta.py", "--base", base),
                    root,
                    run,
                    timeout=1800,
                )
            ),
        ),
        ("pins", lambda: pins(root, run)),
        (
            "tip-audit",
            lambda: _code_summary(
                _step(
                    "tip-audit",
                    ("make", "tip-audit", "ARGS=--require-tip"),
                    root,
                    run,
                    timeout=600,
                )
            ),
        ),
    ]
    red = 0
    for name, action in steps:
        code, detail = action()
        if code != 0:
            red += 1
        print(f"land-check: {name:<12} · exit {code} · {detail}", flush=True)
    if red:
        print(f"land-check: red — {red} of {len(steps)} step(s) red against {base}")
        return 1
    print(f"land-check: green — {len(steps)} of {len(steps)} step(s) green against {base}")
    return 0


def _code_summary(step: tuple[Ran, str]) -> tuple[int, str]:
    ran, detail = step
    return ran.code, detail


def _junit_counts(path: Path) -> tuple[int, int, int] | None:
    """`(passed, failed, skipped)` from the junit xml, or None when it did not report."""
    try:
        root = ET.parse(path).getroot()  # noqa: S314 - our own pytest wrote this junit report
    except (OSError, ET.ParseError):
        return None
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    if not suites or tests == 0:
        return None
    return tests - failures - errors - skipped, failures + errors, skipped


#: How many failing nodeids a red child prints beside its one-line summary.
RED_TAIL = 12


def _red_nodeids(output: str, limit: int = RED_TAIL) -> list[str]:
    """The failing nodeids pytest printed in its short summary, ordered, deduped, capped.

    A red child only printed its one line and exit code before: the child's `FAILED ...` lines
    were captured and discarded, so a CI log named the gate and none of the tests.
    """
    ids: list[str] = []
    for line in output.splitlines():
        match = re.match(r"^\s*(?:FAILED|ERROR)\s+(\S+)", line)
        if match and match.group(1) not in ids:
            ids.append(match.group(1))
    return ids[:limit]


def _junit_failed(path: Path) -> list[str]:
    """`classname::name` per failing or erroring testcase in a junit report, or `[]`."""
    try:
        root = ET.parse(path).getroot()  # noqa: S314 - our own pytest wrote this junit report
    except (OSError, ET.ParseError):
        return []
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    ids: list[str] = []
    for suite in suites:
        for case in suite.iter("testcase"):
            if case.find("failure") is None and case.find("error") is None:
                continue
            said = "::".join(one for one in (case.get("classname"), case.get("name")) if one)
            if said and said not in ids:
                ids.append(said)
    return ids[:RED_TAIL]


def record_selection(
    base: str, root: Path = ROOT, run: Runner = proc.run, python: str | None = None
) -> tuple[int, str]:
    """Record this tree's nodeid-level shadow selection with `observe affected --record`.

    The selection is for `base..HEAD` and its `head_sha` is this tree's head sha (`--head`),
    the sha the observed truth run's clean `git_snapshots` row will name: one lake, one sha,
    one join. Telemetry like every selection record -- the caller prints the line and never
    turns it into the suite's exit code.
    """
    head = head_sha(root, run)
    if not head:
        return 1, "no head sha in this tree — selection not recorded"
    exe = python or sys.executable
    ran = run(
        (
            exe,
            str(OBSERVE),
            "affected",
            "--base",
            base,
            "--head",
            head,
            "--pr",
            head,
            "--record",
            "--json",
        ),
        cwd=root,
        timeout=600,
    )
    if ran.code != 0:
        return ran.code, f"observe affected exited {ran.code} — selection not recorded"
    try:
        data = json.loads(ran.stdout)
    except ValueError:
        return 1, "observe affected printed no JSON — selection not recorded"
    selected = len(data.get("selected") or [])
    return 0, (
        f"recorded mode={data.get('mode')} · {selected} nodeid(s) at {head[:12]} (pr {head[:12]})"
    )


def run_suite(
    root: Path = ROOT,
    run: Runner = proc.run,
    python: str | None = None,
    base: str | None = None,
) -> int:
    """Run `scripts/tests` once on a clean tree through the observer; write the green receipt.

    The truth run is `observe run land-suite -- <pytest argv>`: its `runs` row (`stage`,
    `exit_code`, `verdict`, counts) and `test_results` rows land in the lake, and the receipt's
    counts are read back from that row. ``base`` also records the landing's shadow selection at
    this tree's head sha (`record_selection`) before the suite starts.
    """
    if dirty(root, run):
        print("land-suite: exit 2 — NOT MEASURED: tree is dirty; commit, then run make land-suite")
        return NOT_MEASURED
    exe = python or sys.executable
    try:
        workers = suite_workers()
        argv = suite_argv(exe, None, workers=workers)
    except SuiteConfigError as exc:
        print(f"land-suite: exit 2 — NOT MEASURED: {exc}")
        return NOT_MEASURED
    if base:
        code, detail = record_selection(base, root, run, python=exe)
        print(f"land-suite: selection · exit {code} · {detail}", flush=True)
    else:
        print(
            "land-suite: selection not recorded — no BASE given (pass BASE=<integration tip>"
            " so make escape-rate can join a truth run to a selection)",
            flush=True,
        )
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="land-suite-") as tmp:
        run_file = Path(tmp) / "run.json"
        env = {**os.environ, RUN_ID_OUT_ENV: str(run_file)}
        ran = run((exe, str(OBSERVE), "run", STAGE, "--", *argv), cwd=root, env=env, timeout=3600)
        seconds = round(time.monotonic() - started, 1)
        run_id = published_run_id(run_file)
    if ran.code != 0:
        said = _summary("parity", ran)
        print(f"land-suite: red — no green receipt written (pytest exit {ran.code}: {said})")
        ids = _red_nodeids(ran.stdout + "\n" + ran.stderr) or _junit_failed(root / JUNIT)
        for one in ids:
            print(f"land-suite:   red: {one}")
        return ran.code
    row = run_row(run_id)
    if row is None:
        print(
            "land-suite: exit 2 — NOT MEASURED: the observed run left no `runs` row in the lake"
            f" (run id {run_id or 'unpublished'}): the receipt's counts have no owner"
        )
        return NOT_MEASURED
    refusal = skip_refusal(run_id)
    if refusal:
        print(f"land-suite: exit 2 — NOT MEASURED: {refusal}")
        return NOT_MEASURED
    passed = row.get("passed")
    failed = row.get("failed")
    skipped = row.get("skipped") or 0
    xfail = row.get("xfail") or 0
    if row["stage"] != STAGE or failed != 0 or not isinstance(passed, int) or passed <= 0:
        print(
            "land-suite: exit 2 — NOT MEASURED: the run row is not a green truth run"
            f" (stage {row['stage']!r}, verdict {row['verdict']!r}, passed {passed!r},"
            f" failed {failed!r})"
        )
        return NOT_MEASURED
    head = head_sha(root, run)
    if row.get("sha") != head or row.get("dirty") is not False:
        print(
            "land-suite: exit 2 — NOT MEASURED: the truth run's git snapshot is not this clean"
            f" tree (snapshot sha {str(row.get('sha'))[:12] or '?'}, dirty {row.get('dirty')!r};"
            f" head {head[:12] or '?'})"
        )
        return NOT_MEASURED
    tests = passed + failed + skipped + xfail
    receipt = {
        "digest": tree_digest(root, run),
        "sha": head,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "xfail": xfail,
        "tests": tests,
        "seconds": seconds,
        "workers": workers,
        "run": run_id,
        "when": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    path = root / RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        f"land-suite: green — {passed} passed, {skipped} skipped in {seconds} s"
        f" ({workers} workers); receipt written {RECEIPT}"
        f" (digest {receipt['digest'][:12]}, sha {receipt['sha'][:12]}, run {str(run_id)[:12]})"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", metavar="SHA", help="the commit this lane started from (a sha)")
    parser.add_argument(
        "--lane",
        metavar="LANE",
        help="the lane's name: a diff touching code (including .github/workflows/*.yml) then "
        "needs a landable verdict in harness-local/agent-workflow/reviews/<lane>.json "
        "(docs/config only owes none)",
    )
    parser.add_argument(
        "--suite", action="store_true", help="run scripts/tests and write the receipt"
    )
    parser.add_argument(
        "--precheck",
        action="store_true",
        help="the fast merged-tree precheck before the suite (scripts/land_precheck.py): six "
        "bounded stages, stopping at the first red; --base is the pre-merge sha",
    )
    args = parser.parse_args(argv)
    modes = [on for on in (args.suite, bool(args.lane), args.precheck) if on]
    if len(modes) > 1:
        print("land-check: exit 2 — NOT MEASURED: --suite, --lane, --precheck differ in mode")
        return NOT_MEASURED
    if args.suite:
        return run_suite(base=args.base)
    if args.precheck:
        import land_precheck  # pyrefly: ignore[missing-import] - a sibling script

        return land_precheck.run_precheck(args.base)
    return run_checks(args.base, lane=args.lane)


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
