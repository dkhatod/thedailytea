"""The landing floor: one command that runs the existing verbs in order, and a suite receipt.

`make land-check BASE=<sha>` is what a lander runs at the merged tip (or before the merge): it
sequences the verbs the tree already owns -- `tip_stamps.py --signal` (the same HEAD-stamp signal
`make verify-changed` runs first; it grades the committed certificate at `HEAD`, not the worktree
copy), `verify_changed.py` (the owner tests by the diff), the parity trio,
`check_sizes.py --changed <base> --base <base>`, the static delta, `check_comments.py` (the
unmarked-comment pins, whole tree: 2 s, and the ratchet `make verify-static` alone never ran in CI
-- the +428 drift the 18 Dec rebaseline reconciled), the pins re-derived from this tree,
`make tip-audit ARGS=--require-tip` and the corpus-quality stage -- and prints one line per step
with its exit code.
Exit 0
only when every step is green; exit 2 "NOT MEASURED" when `BASE` is missing or is not a sha,
because a base guessed from a stale claim is the failure `verify_changed.py` already refuses.

`make land-suite` (`--suite`) is the full Python suite (`SUITE_PATHS` = scripts/tests,
backend/tests, harness/tests) on a **clean tree**, recorded as `evidence/suite_green.json`:
`{digest, sha, scope, passed, failed, skipped, xfail, tests, seconds, workers, run, when}`
where `digest` is sha256 over the sorted `git ls-files -s` lines (mode, blob sha1, path) with the
receipt file itself excluded. Committing only the receipt therefore leaves the digest identical:
the receipt names the tree's content, not the commit date or the receipt's own existence. The suite
runs through the observer (`observe run land-suite -- <pytest argv>`): its `runs` row and
`test_results` rows land in the lake and the receipt's counts are read back from that row;
`BASE=<tip>`
also records the landing's nodeid-level shadow selection (`observe affected --record`) at this
tree's
head sha before the suite so `make escape-rate` can join the two. A failing suite writes no receipt
at
all, and a dirty tree is refused with exit 2 before pytest is started. `tip_audit.py` reads the
receipt and recomputes the digest; that check is `suite_green`
and lives here because this module owns the receipt's shape and digest rule.

The suite runs in parallel through xdist: `-n auto --dist loadfile -p no:randomly` (one owner,
`suite_argv`, also used by `scripts/known_reds.py`'s nightly `scripts-tests`, which passes its own
narrower `tests="scripts/tests"`). `scope` names `SUITE_PATHS`; `suite_green` refuses a narrower
scope. `backend/tests` needs `TEST_DATABASE_URL` + a migrated test database, else the DB tests
skip naming it and skip_guard refuses (exit 2, NOT MEASURED). `LAND_SUITE_WORKERS`
caps the width (`auto` default, `logical`, or a positive whole number; anything else is refused
with exit 2 before pytest starts). `-n auto` still obeys the root `conftest.py` capacity-profile
clamp (`max_njobs`), and `workers` in the receipt records the knob's value, not the resolved width.

`--lane <lane>` (`make land-check BASE=<sha> LANE=<lane>`, or `ARGS='--lane <lane>'`) adds the
review-verdict rule in front of the nine stages: a diff that touches code (not docs/config only)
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
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT),):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import land_obligations  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
import review_verdict  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.home import run_root  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]
from land_corpus import corpus_step, run_corpus  # noqa: E402  # pyrefly: ignore[missing-import]
from land_rows import (  # noqa: E402  # pyrefly: ignore[missing-import]
    EVIDENCE,
    _summary,
    corpus_receipt_refusal,
    corpus_skipped,
    failed_nodeids,
    junit_failed,
    published_run_id,
    red_nodeids,
    run_row,
    skip_refusal,
)
from land_suite_config import (  # noqa: E402  # pyrefly: ignore[missing-import]
    CORPUS_DIR,
    CORPUS_RECEIPT,
    DEFAULT_WORKERS,  # noqa: F401
    DIST_FLAGS,  # noqa: F401
    OWNER_TESTS_CAP_ENV,
    SUITE_PATHS,
    WORKERS_ENV,  # noqa: F401
    SuiteConfigError,
    clamped_workers,  # noqa: F401
    corpus_skip_line,
    scope_covers,
    scope_refusal,
    suite_argv,
    suite_workers,
    worker_flags,  # noqa: F401
)
from verdict_sources import sizes_argv  # noqa: E402  # pyrefly: ignore[missing-import]

RECEIPT = "evidence/suite_green.json"
JUNIT = ".cache/land_suite_junit.xml"
#: The observer stage the landing's truth run records (`escape_scoring.TRUTH_STAGE`).
STAGE = "land-suite"
# why: land_obligations resolves the land-check:<stage> invokers from this tuple · land_check
CHECK_STAGES: tuple[str, ...] = (
    "wall-signal",
    "owner-tests",
    "parity trio",
    "sizes",
    "static delta",
    "comments",
    "pins",
    "tip-audit",
    "corpus-quality",
)
#: This tree's observer CLI (`harness/bin/observe`): the one owner of `observe run` and
#: `observe affected --record`.
OBSERVE = ROOT / "harness" / "bin" / "observe"
#: The caller-chosen run-id sink `observe run` writes its own id to (`pointers.RUN_ID_OUT_ENV`).
RUN_ID_OUT_ENV = "TDTOBS_RUN_ID_OUT"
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


def git(root: Path, *args: str, run: Runner = proc.run) -> Ran:
    """One git question through the repo's one subprocess seam."""
    return run(("git", *args), cwd=root, timeout=60)


def dirty(root: Path = ROOT, run: Runner = proc.run) -> bool:
    """Whether the tree has any staged, unstaged or untracked change."""
    ran = git(root, "status", "--porcelain", run=run)
    return ran.code != 0 or bool(ran.stdout.strip())


def tree_digest(root: Path = ROOT, run: Runner = proc.run) -> str:
    """sha256 over the sorted `git ls-files -s` lines, minus the receipt artifacts.

    Content-addressed, not date- or sha-addressed: committing a receipt changes HEAD and adds
    one tracked line, and both are dropped from the digest on purpose, so the tree a receipt
    certified is the tree this recomputes at.
    """
    ran = git(root, "ls-files", "-s", run=run)
    if ran.code != 0:
        return ""
    lines = []
    for line in ran.stdout.splitlines():
        _meta, _, path = line.partition("\t")
        if line.strip() and path not in (RECEIPT, CORPUS_RECEIPT, EVIDENCE):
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
        receipt = land_obligations.load_receipt(path)
    except (OSError, ValueError) as exc:
        audit.red("suite", subject, f"{RECEIPT} unreadable ({exc}): run `make land-suite`")
        return
    got = tree_digest(root, run)
    passed = receipt.get("passed", 0) if isinstance(receipt, dict) else 0
    failed = receipt.get("failed") if isinstance(receipt, dict) else None
    counts_green = failed == 0 and isinstance(passed, int) and not isinstance(passed, bool)
    counts_green = counts_green and passed > 0
    corpus = receipt.get("corpus_skipped") if isinstance(receipt, dict) else None
    corpus_ok = isinstance(corpus, int) and not isinstance(corpus, bool) and corpus >= 0
    scope = receipt.get("scope") if isinstance(receipt, dict) else None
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
    elif not scope_covers(scope):
        audit.red("suite", subject, scope_refusal(RECEIPT, scope))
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
    elif not corpus_ok:
        audit.red(
            "suite",
            subject,
            f"{RECEIPT} names no integer corpus_skipped: run `make land-suite` on a clean tree",
        )
    elif obligations_refusal := land_obligations.receipt_refusal(receipt, root):
        audit.red("suite", subject, obligations_refusal)
    else:
        refusal = corpus_receipt_refusal(root, got)
        if refusal:
            audit.red("suite", subject, refusal)
        else:
            if corpus:
                print(corpus_skip_line(corpus))
            audit.ok("suite", subject)


# why: owner-tests fallback measured ~995 s on 4-vCPU PR-base (rot #15) · owner-approved 18 Dec 2026
# why: 1200 s leaves ~205 s headroom; other stages keep 900 s default · owner-approved 18 Dec 2026
OWNER_TESTS_CAP = 1200


def _step(
    kind: str,
    argv: Sequence[str],
    root: Path,
    run: Runner,
    timeout: float = 900,
    env: dict[str, str] | None = None,
):
    started = time.monotonic()
    extra = {"env": env} if env is not None else {}
    ran = run(tuple(argv), cwd=root, timeout=timeout, **extra)
    detail = f"{_summary(kind, ran)} ({time.monotonic() - started:.1f} s)"
    if ran.code != 0:
        ids = red_nodeids(ran.stdout + "\n" + ran.stderr)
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
        code, detail = review_gate(base, lane, root, run)
        print(f"land-check: {'review':<12} · exit {code} · {detail}", flush=True)
        if code != 0:
            print(f"land-check: red — review refused against {base}; the nine stages did not run")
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
                    "owner-tests",
                    (python, "scripts/verify_changed.py", "--base", base),
                    root,
                    run,
                    timeout=OWNER_TESTS_CAP,
                    env={**os.environ, OWNER_TESTS_CAP_ENV: str(OWNER_TESTS_CAP)},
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
        (
            "comments",
            lambda: _code_summary(
                _step("comments", (python, "scripts/check_comments.py"), root, run)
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
        ("corpus-quality", lambda: corpus_step(root, run, python)),
    ]
    red = 0
    exits: dict[str, int] = {}
    for name, action in steps:
        code, detail = action()
        exits[name] = code
        if code != 0:
            red += 1
        print(f"land-check: {name:<12} · exit {code} · {detail}", flush=True)
    blocking = land_obligations.report({f"land-check:{n}": c for n, c in exits.items()}, root)
    if red:
        print(f"land-check: red — {red} of {len(steps)} step(s) red against {base}")
        return 1
    if blocking:
        print(f"land-check: red — {blocking} blocking obligation(s) not PASSED against {base}")
        return 1
    print(f"land-check: green — {len(steps)} of {len(steps)} step(s) green against {base}")
    return 0


def _code_summary(step: tuple[Ran, str]) -> tuple[int, str]:
    ran, detail = step
    return ran.code, detail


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
    """Run the whole Python suite once on a clean tree through the observer; write the receipt.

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
        ids = red_nodeids(ran.stdout + "\n" + ran.stderr) or junit_failed(root / JUNIT)
        if not ids:
            ids = failed_nodeids(run_id)
        if not ids:
            native = run_root() / run_id / "native" / "pytest.xml" if run_id else None
            ids = junit_failed(native) if native is not None else []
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
    suite = land_obligations.suite_report(root, run_id, workers)
    obligation_refusal = land_obligations.receipt_refusal(suite, root)
    corpus_count = corpus_skipped(run_id)
    if obligation_refusal:
        print(f"land-suite: exit 2 — NOT MEASURED: {obligation_refusal}")
    if corpus_count is None:
        print(
            "land-suite: exit 2 — NOT MEASURED: the truth run's skipped rows could not be read"
            " from the lake"
        )
        return NOT_MEASURED
    corpus_present_failure = bool(corpus_count and (root / CORPUS_DIR).is_dir())
    if corpus_present_failure:
        print(
            "land-suite: exit 2 — NOT MEASURED: the truth run reports"
            f" {corpus_count} corpus-guarded skip(s) while the corpus is present in this tree;"
            " run `make land-corpus` on the repo-context tree"
        )
    if obligation_refusal or corpus_present_failure:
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
        "scope": list(SUITE_PATHS),
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "xfail": xfail,
        "corpus_skipped": corpus_count,
        "tests": tests,
        "seconds": seconds,
        "workers": workers,
        "run": run_id,
        "obligations": suite["obligations"],
        "hermeticity": suite["hermeticity"],
        "when": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    path = root / RECEIPT
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    missing = suite["hermeticity"]["missing"]
    print(
        f"land-suite: hermeticity · missing:"
        f" {', '.join(missing) if missing else 'none — every declared input present'}",
        flush=True,
    )
    print(
        f"land-suite: green — {passed} passed, {skipped} skipped in {seconds} s"
        f" ({workers} workers; scope {', '.join(SUITE_PATHS)}); receipt written {RECEIPT}"
        f" (digest {receipt['digest'][:12]}, sha {receipt['sha'][:12]}, run {str(run_id)[:12]})"
    )
    if corpus_count:
        print(corpus_skip_line(corpus_count))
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
        "--suite",
        action="store_true",
        help="run the whole Python suite and write the receipt",
    )
    parser.add_argument(
        "--precheck",
        action="store_true",
        help="the fast merged-tree precheck before the suite (scripts/land_precheck.py): seven "
        "bounded stages, stopping at the first red; --base is the pre-merge sha",
    )
    parser.add_argument("--corpus", action="store_true", help="run the corpus-quality stage")
    args = parser.parse_args(argv)
    modes = [on for on in (args.suite, bool(args.lane), args.precheck, args.corpus) if on]
    if len(modes) > 1:
        print("land-check: exit 2 — NOT MEASURED: mode flags differ in mode")
        return NOT_MEASURED
    if args.suite:
        return run_suite(base=args.base)
    if args.corpus:
        return run_corpus()
    if args.precheck:
        import land_precheck  # pyrefly: ignore[missing-import] - a sibling script

        return land_precheck.run_precheck(args.base)
    return run_checks(args.base, lane=args.lane)


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
