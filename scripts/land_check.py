"""The landing floor: one command that runs the existing verbs in order, and a suite receipt.

`make land-check BASE=<sha>` is what a lander runs at the merged tip (or before the merge): it
sequences the verbs the tree already owns -- `verify_changed.py` (the owner tests by the diff),
the parity trio, `check_sizes.py --changed`, the static delta, the pins re-derived from this tree,
and `make tip-audit ARGS=--require-tip` -- and prints one line per step with its exit code. Exit 0
only when every step is green; exit 2 "NOT MEASURED" when `BASE` is missing or is not a sha,
because a base guessed from a stale claim is the failure `verify_changed.py` already refuses.

`make land-suite` (`--suite`) is the full `scripts/tests` run on a **clean tree**, observed
through `observe run land-suite -- <pytest argv>` so the truth run lands in the lake as one
`runs` row (`stage='land-suite'`, `exit_code`, `verdict`, counts) with one `test_results` row per
test and one `git_snapshots` row (`sha` = this tree, `dirty = false`). The receipt
`evidence/suite_green.json` keeps `{digest, sha, passed, failed, skipped, xfail, tests, seconds, workers, run,
when}`: `digest` is sha256 over the sorted `git ls-files -s` lines (mode, blob sha1, path) with
the receipt file itself excluded. Committing only the receipt therefore leaves the digest
identical: the receipt names the tree's content, not the commit date or the receipt's own
existence. `passed`/`failed`/`skipped`/`xfail` come from the observed run row -- the observer
refuses a caller's `--junitxml` (`binding.inspect_command`), so no junit file is written by
this floor -- `skipped` excludes xfails (the run row keeps them apart), `tests` is their sum
(`passed + failed + skipped + xfail`, the run row's counted outcomes), and `run` is the row
they came from. Before certifying the receipt, `run_suite` requires the truth run's joined
`git_snapshots` row to name this tree's head sha with `dirty = false`; a missing, dirty or
other-sha snapshot refuses exit 2 and writes no receipt. A failing suite writes no receipt at
all, and a dirty tree is refused with exit 2 before pytest is started. `tip_audit.py` reads the
receipt and recomputes the digest; that check is `suite_green` and lives here because this
module owns the receipt's shape and digest rule.

The suite runs in parallel through xdist: `-n auto --dist loadfile -p no:randomly` (one owner,
`suite_argv`, also used by `scripts/known_reds.py`'s nightly `scripts-tests`). `LAND_SUITE_WORKERS`
caps the width (`auto` default, `logical`, or a positive whole number; anything else is refused
with exit 2 before pytest starts). `-n auto` still obeys the root `conftest.py` capacity-profile
clamp (`max_njobs`), and `workers` in the receipt records the knob's value, not the resolved width.

**The landing's shadow selection is recorded with the same run.** With `BASE=<integration tip>`
(`make land-suite BASE=<sha>`), `run_suite` first records the nodeid-level shadow selection for
`BASE..HEAD` at this tree's head sha through `observe affected --record --base <BASE> --head
<sha> --pr <sha> --json`: one `selection_runs` row in the lake at the same clean sha the truth
run then measures, so `escape_report` (and `make escape-rate`) joins the two with no federation.
Recording is telemetry like `observe affected`'s: a refusal prints its line and never changes the
suite's exit code. Without `BASE` no selection is recorded and the line says so.

`--lane <lane>` (`make land-check BASE=<sha> LANE=<lane>`, or `ARGS='--lane <lane>'`) adds the
review-verdict rule in front of the six stages: a diff that touches code (not docs/config only)
needs `harness-local/agent-workflow/reviews/<lane>.json` with a landable verdict and
`blockers: []`, read through `scripts/review_verdict.py` (the validator that already owns the
shape). A workflow YAML under `.github/workflows/` is code too: a change there moves the gate
itself, so it owes a verdict like a script. The file is untracked and local, so a missing one is
exit 2 NOT MEASURED; the default path (no `--lane`) never asks for it and CI never passes it.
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
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _path in (str(ROOT),):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import review_verdict  # noqa: E402  # pyrefly: ignore[missing-import] - a sibling script
from harness.core import proc  # noqa: E402  # pyrefly: ignore[missing-import]
from harness.core.ran import Ran  # noqa: E402  # pyrefly: ignore[missing-import]

RECEIPT = "evidence/suite_green.json"
#: The observer stage the landing's truth run records (`escape_scoring.TRUTH_STAGE`).
STAGE = "land-suite"
#: This tree's observer CLI (`harness/bin/observe`): the one owner of `observe run` and
#: `observe affected --record`.
OBSERVE = ROOT / "harness" / "bin" / "observe"
#: The caller-chosen run-id sink `observe run` writes its own id to (`pointers.RUN_ID_OUT_ENV`).
RUN_ID_OUT_ENV = "TDTOBS_RUN_ID_OUT"
WORKERS_ENV = "LAND_SUITE_WORKERS"
DEFAULT_WORKERS = "auto"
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


def suite_argv(
    python: str,
    junit: Path | str | None = None,
    *,
    tests: str = "scripts/tests",
    workers: str | None = None,
) -> tuple[str, ...]:
    """The one parallel `scripts/tests` argv the landing floor and the nightly ratchet share.

    `-p no:randomly` is the repo's standard guard: a ratchet reads a set, and a frozen test whose
    verdict depended on which test ran before it would flip between nights (measured 16 Dec).
    ``junit=None`` omits `--junitxml`: the observed truth run refuses a caller-supplied one
    (`binding.inspect_command` allows only the run-native path) and its counts come from the run
    row instead.
    """
    argv = (
        python,
        "-m",
        "pytest",
        tests,
        "-q",
        "-n",
        suite_workers(workers),
        "--dist",
        "loadfile",
        "-p",
        "no:randomly",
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
        "owner-tests": r"\d+ of \d+|no python changed|whole suite|verify-changed: base",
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
    return ran, f"{_summary(kind, ran)} ({time.monotonic() - started:.1f} s)"


def pins(root: Path = ROOT, run: Runner = proc.run) -> tuple[int, str]:
    """Re-derive the pins and prove the tree did not move: a stale pin is rewritten and red.

    The tree must be clean before `rederive.py` runs: a re-derivation committed mid-dirty would
    fold a lane's uncommitted edit into a pin. On a clean tree an idempotent re-derive leaves the
    bytes identical (exit 0); a stale pin is rewritten and `git diff` names the files, which the
    lane commits.
    """
    if dirty(root, run):
        return 1, "tree is dirty — commit first, then re-derive the pins"
    ran = run((sys.executable, "scripts/rederive.py"), cwd=root, timeout=600)
    if ran.code != 0:
        tail = (ran.stdout + "\n" + ran.stderr).strip().splitlines()
        return ran.code, tail[-1][:160] if tail else f"rederive exited {ran.code}"
    diff = git(root, "diff", "--name-only", run=run)
    moved = [one for one in diff.stdout.splitlines() if one.strip()]
    if moved:
        return 1, f"stale pin(s) rewritten ({', '.join(moved)}) — commit the re-derivation"
    return 0, "pins match this tree (rederive byte-identical)"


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
        # Cheap refusal first: the six stages cost minutes, and a missing or blocked verdict is
        # answered in one git call. The six steps did not run, so say that rather than "0 of 6".
        code, detail = review_gate(base, lane, root, run)
        print(f"land-check: {'review':<12} · exit {code} · {detail}", flush=True)
        if code != 0:
            print(f"land-check: red — review refused against {base}; the six stages did not run")
            return code
    python = sys.executable
    steps: list[tuple[str, Callable[[], tuple[int, str]]]] = [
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
            lambda: _code_summary(
                _step("sizes", (python, "scripts/check_sizes.py", "--changed", base), root, run)
            ),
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


def run_row(run_id: str | None) -> dict[str, object] | None:
    """The observed run row the receipt's counts come from, or ``None`` when there is none.

    One read-only lake question (fail-soft: a missing lake or table reads as no row, never a
    crash): the counts are the observer's own for the truth run, not a parsed log or junit file.
    The row's `git_snapshots` join (`sha`, `dirty`; both ``None`` without a snapshot row) lets
    `run_suite` refuse a receipt for a tree other than the one the run measured.
    """
    if not run_id:
        return None
    try:
        from harness.bin.tdt_test_visibility import lake  # pyrefly: ignore[missing-import]

        conn = lake.connect(read_only=True)
    except Exception:
        return None
    try:
        row = conn.execute(
            "SELECT r.stage, r.exit_code, r.verdict, r.passed, r.failed, r.skipped, r.xfail,"
            " g.sha, g.dirty FROM runs r LEFT JOIN git_snapshots g ON g.run_id = r.run_id"
            " WHERE r.run_id = ?",
            [run_id],
        ).fetchone()
    except Exception:
        return None
    finally:
        with suppress(Exception):
            conn.close()
    if not row:
        return None
    stage, exit_code, verdict, passed, failed, skipped, xfail, snapshot_sha, snapshot_dirty = row
    return {
        "stage": stage,
        "exit_code": exit_code,
        "verdict": verdict,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "xfail": xfail if isinstance(xfail, int) and not isinstance(xfail, bool) else 0,
        "sha": snapshot_sha,
        "dirty": snapshot_dirty,
    }


def _published_run_id(path: Path) -> str | None:
    """The run id `observe run` published to the caller's private file, or ``None``."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    run_id = data.get("run") if isinstance(data, dict) else None
    return run_id if isinstance(run_id, str) and run_id else None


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
    this tree's head sha (``record_selection``) before the suite starts.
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
        run_id = _published_run_id(run_file)
    if ran.code != 0:
        said = _summary("parity", ran)
        print(f"land-suite: red — no green receipt written (pytest exit {ran.code}: {said})")
        return ran.code
    row = run_row(run_id)
    if row is None:
        print(
            "land-suite: exit 2 — NOT MEASURED: the observed run left no `runs` row in the lake"
            f" (run id {run_id or 'unpublished'}): the receipt's counts have no owner"
        )
        return NOT_MEASURED
    passed, failed, skipped = row["passed"], row["failed"], row["skipped"]
    xfail = row.get("xfail", 0)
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
    counts = [passed, failed, skipped, xfail]
    tests = sum(one for one in counts if isinstance(one, int) and not isinstance(one, bool))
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
    args = parser.parse_args(argv)
    if args.suite and args.lane:
        print("land-check: exit 2 — NOT MEASURED: --suite and --lane are different modes")
        return NOT_MEASURED
    if args.suite:
        return run_suite(base=args.base)
    return run_checks(args.base, lane=args.lane)


if __name__ == "__main__":  # pragma: no cover - the shell's entry point
    raise SystemExit(main(sys.argv[1:]))
