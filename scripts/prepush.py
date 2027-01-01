"""The local prepush gate: the CI floor plus the cheap docs checks, composed not re-spelled.

`make prepush [BASE=<sha>] [ARGS=--dry-run]` is the one local pre-push route. It composes owners
that already exist:

- `diff-check` runs `git diff --check <base>` so whitespace and blank-line-at-EOF reds (the #156
  class) fail locally instead of in CI;
- `docs-examples` runs `scripts/check_examples.py --no-run` and refuses any documented command
  naming a missing target or script (the static layer, zero children);
- the floor is `scripts/land_check.py`'s own run: wall-signal, owner-tests
  (`scripts/verify_changed.py` and `verify-static-changed`, whose selected tests are non-`-x`),
  parity trio, sizes, static delta, comments, pins (`scripts/rederive.py --check`, read-only, so
  prepush never writes the tree), tip-audit. citations/freshness/headings/vocab and
  ruff/format live inside the static stages; concepts and scripts inventory live in the pins
  stage's check.

The slow private-corpus truth run (`corpus-quality`) is skipped here and said out loud: CI has no
corpus so its floor reports it NOT MEASURED, and `make land-corpus` remains the repo-context
command. CI-only work is listed as not reproduced locally rather than claimed. `--dry-run`
audits the nightly/verify workflows and prints the stage, CI-job and aggregator plan without
running checks. Every stage runs, so one red never hides the next: any red stage returns 1, and
only a whole run with no red is NOT MEASURED (2). The gate is bounded to the selected owner tests
and the floor's own caps. Exit: 0 green, 1 red, 2 NOT MEASURED (no base, a base not in this
repo, or a required tool missing/timed out); each row names the tool's own exit. CI remains the
gate; this is its local preflight.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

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
DEFAULT_BRANCH = "main"
REVAMP_REF = "revamp/backend-revamp"
NIGHTLY_REF_KEY = "github.event.inputs.ref || github.ref_name"
VERIFY_JOB_PARITY: tuple[tuple[str, str], ...] = (
    ("backend", "required aggregate check; needs every blocking job, rejects non-success"),
    ("backend-floor", "floor only (land-check); conditional Postgres for integration pins"),
    ("land-suite", "manual workflow_dispatch only"),
    ("static", "vulture@100 + PII + docs-drift + import-linter + seam + static stage"),
    ("frontend", "observed Vitest"),
    ("frontend-check", "svelte-check"),
    ("e2e", "Playwright @smoke"),
    ("security", "zizmor + pip-audit + gitleaks history scan"),
    ("docker-boot", "build once + migrate + compose boot + /readyz"),
    ("env-matrix", "env -i matte/picture tests"),
    ("drills", "fault drills D1/D2/D4 with Postgres"),
    ("telemetry", "non-blocking if: always() ingest, shadow record, PR comment, upload"),
)
NIGHTLY_BROAD_JOBS = ("e2e", "coverage", "slow-tests", "drills", "schemathesis")


def read_only_run(run: Runner) -> Runner:
    def wrapped(argv: tuple[str, ...], **kwargs: Any) -> Ran:
        words = tuple(str(one) for one in argv)
        if "scripts/rederive.py" in words and "--check" not in words:
            words = (*words, "--check")
        return run(words, **kwargs)

    return wrapped


def read_only_floor(selected: str, *, root: Path = ROOT, run: Runner = proc.run) -> int:
    return land_check.run_checks(
        selected, root=root, run=read_only_run(run), include_corpus=False, source=True
    )


def _workflow_doc(root: Path, name: str) -> dict | None:
    path = root / ".github" / "workflows" / name
    if not path.is_file():
        return None
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return None
    return loaded if isinstance(loaded, dict) else None


def _triggers(doc: dict) -> dict:
    triggers = doc.get("on", doc.get(True))
    return triggers if isinstance(triggers, dict) else {}


def _job_names(root: Path, name: str) -> tuple[str, ...]:
    doc = _workflow_doc(root, name) or {}
    jobs = doc.get("jobs") or {}
    return tuple(jobs) if isinstance(jobs, dict) else ()


def audit_workflows(root: Path = ROOT) -> tuple[int, list[str]]:
    nightly = _workflow_doc(root, "nightly.yml")
    verify = _workflow_doc(root, "verify.yml")
    if nightly is None or verify is None:
        return NOT_MEASURED, [
            "prepush: audit NOT MEASURED — nightly.yml or verify.yml is absent or unreadable"
        ]
    findings: list[str] = []
    lines: list[str] = []
    triggers = _triggers(nightly)
    for duplicate in ("push", "pull_request"):
        if duplicate in triggers:
            findings.append(f"nightly has duplicate {duplicate} trigger")
    dispatch = triggers.get("workflow_dispatch")
    inputs = dispatch.get("inputs") if isinstance(dispatch, dict) else None
    ref_input = inputs.get("ref") if isinstance(inputs, dict) else None
    ref_ok = (
        isinstance(ref_input, dict)
        and ref_input.get("default") == ""
        and ref_input.get("type") == "string"
    )
    if not ref_ok:
        findings.append("nightly workflow_dispatch has no empty-default string ref input")
    jobs = nightly.get("jobs") or {}
    checkouts = [
        step
        for job in jobs.values()
        if isinstance(job, dict)
        for step in (job.get("steps") or [])
        if isinstance(step, dict) and str(step.get("uses", "")).startswith("actions/checkout@")
    ]
    wired = [
        step
        for step in checkouts
        if "github.event.inputs.ref" in str((step.get("with") or {}).get("ref", ""))
    ]
    if not checkouts or len(wired) != len(checkouts):
        findings.append(f"nightly checkout ref input wired in {len(wired)}/{len(checkouts)} steps")
    schedule = triggers.get("schedule")
    schedule_ok = isinstance(schedule, list) and any(
        isinstance(row, dict) and isinstance(row.get("cron"), str) and row.get("cron")
        for row in schedule
    )
    if not schedule_ok:
        findings.append("nightly has no schedule cron trigger")
    key_expr = "${{ " + NIGHTLY_REF_KEY + " }}"
    if key_expr not in str(nightly.get("run-name", "")):
        findings.append("nightly run-name does not record the canonical ref key")
    concurrency = nightly.get("concurrency") or {}
    group = str(concurrency.get("group", "")) if isinstance(concurrency, dict) else ""
    if key_expr not in group:
        findings.append("nightly concurrency does not use the canonical ref key")
    coverage = jobs.get("coverage") or {}
    lake = coverage.get("concurrency") if isinstance(coverage, dict) else None
    lake_group = str(lake.get("group", "")) if isinstance(lake, dict) else ""
    if key_expr not in lake_group:
        findings.append("nightly coverage lake concurrency does not use the canonical ref key")
    find_step = None
    if isinstance(coverage, dict):
        for step in coverage.get("steps") or []:
            if isinstance(step, dict) and step.get("name") == "Find previous nightly lake":
                find_step = step
                break
    if find_step is None:
        findings.append("nightly coverage has no Find previous nightly lake step")
    else:
        find_env = find_step.get("env") or {}
        if str(find_env.get("REF_NAME", "")) != key_expr:
            findings.append("nightly previous-lake REF_NAME does not use the canonical ref key")
        find_run = str(find_step.get("run", ""))
        if "select(.display_title == $branch)" not in find_run or "head_branch" in find_run:
            findings.append(
                "nightly previous-lake lookup does not match the canonical ref key on run-name"
            )
    missing = [job for job in NIGHTLY_BROAD_JOBS if job not in jobs]
    if missing:
        findings.append(f"nightly broad jobs missing: {', '.join(missing)}")
    schedule_note = (
        f"targets default branch {DEFAULT_BRANCH}" if schedule_ok else "MISSING cron trigger"
    )
    lines.append(
        f"prepush: audit nightly · schedule {schedule_note}; dispatch ref"
        f" input {'wired' if ref_ok else 'MISSING'}; checkouts {len(wired)}/{len(checkouts)};"
        f" explicit revamp: gh workflow run nightly.yml --ref {REVAMP_REF} -f ref={REVAMP_REF}"
    )
    lines.append(f"prepush: audit nightly jobs · {', '.join(jobs)}")
    vtriggers = _triggers(verify)
    push = vtriggers.get("push")
    raw_branches = push.get("branches") if isinstance(push, dict) else None
    push_guarded = isinstance(raw_branches, list) and bool(raw_branches)
    branches = [str(one) for one in raw_branches] if isinstance(raw_branches, list) else []
    if not push_guarded:
        findings.append(
            "verify push must declare branch filters (bare all-branch push duplicates lane work)"
        )
    lane_push = [one for one in branches if "lane" in one or one in ("*", "**")]
    if lane_push:
        findings.append(f"verify push duplicates lane work: {', '.join(lane_push)}")
    if "pull_request" not in vtriggers:
        findings.append("verify has no pull_request trigger")
    if "workflow_dispatch" not in vtriggers:
        findings.append("verify has no workflow_dispatch trigger")
    vconcurrency = verify.get("concurrency") or {}
    vgroup = str(vconcurrency.get("group", "")) if isinstance(vconcurrency, dict) else ""
    if "${{ github.event_name }}" not in vgroup or "${{ github.ref }}" not in vgroup:
        findings.append("verify concurrency does not key event and ref")
    lane_note = (
        "push missing/unguarded"
        if not push_guarded
        else ("lane push absent" if not lane_push else f"lane push present: {', '.join(lane_push)}")
    )
    lines.append(
        f"prepush: audit verify · triggers {', '.join(sorted(vtriggers))} +"
        f" push[{', '.join(branches)}]; {lane_note}; merge_group"
        f" {'present' if 'merge_group' in vtriggers else 'absent'}; concurrency"
        f" {'event+ref' if '${{ github.event_name }}' in vgroup else 'MISSING'}"
    )
    lines.append(f"prepush: audit verify jobs · {', '.join(verify.get('jobs') or {})}")
    for finding in findings:
        lines.append(f"prepush: audit FINDING · {finding}")
    return (0 if not findings else RED), lines


def verify_parity(root: Path = ROOT) -> tuple[tuple[str, ...], str, str]:
    jobs = _job_names(root, "verify.yml")
    parity = dict(VERIFY_JOB_PARITY)
    parts = [f"{job}: {parity.get(job, 'unclassified — review CI parity')}" for job in jobs]
    not_reproduced = "; ".join(parts) if parts else "verify.yml jobs not readable"
    aggregator = (
        "verify.yml job backend is the required aggregate: needs every blocking job, always()"
        " rejects missing/failure/cancelled/skipped; telemetry is not in needs"
    )
    return jobs, not_reproduced, aggregator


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
    if ran.code not in (0, 3):
        first = _bounded(out, 1)
        why = first[0][:160] if first else "no output"
        return RED, f"check_examples --no-run: exit {ran.code} — {why} ({seconds:.1f} s)"
    matches = UNRUNNABLE.findall(out)
    if not matches:
        return NOT_MEASURED, (
            f"NOT MEASURED: check_examples printed no unrunnable count (exit {ran.code},"
            f" {seconds:.1f} s)"
        )
    count = int(matches[-1])
    if count:
        rows = [line.strip() for line in out.splitlines() if UNRUNNABLE.search(line)][:3]
        detail = f"{count} documented command(s) unrunnable — fix the missing target/script"
        detail += "".join(f"\n  example: {one[:200]}" for one in rows)
        return RED, f"{detail} ({seconds:.1f} s)"
    return 0, f"check_examples --no-run: 0 unrunnable ({seconds:.1f} s)"


def plan_lines(
    base: str, why: str, root: Path = ROOT, audit_lines: list[str] | None = None
) -> list[str]:
    """The dry-run plan, read from land_check's own stage list rather than a copy."""
    stages = [name for name in land_check.CHECK_STAGES if name != "corpus-quality"]
    jobs, not_reproduced, aggregator = verify_parity(root)
    return [
        f"prepush: dry-run — base {base} ({why})",
        f"prepush: plan diff-check · git diff --check {base}",
        "prepush: plan docs-examples · scripts/check_examples.py --no-run (static layer)",
        f"prepush: plan floor · scripts/land_check.py --base {base} — stages: {', '.join(stages)}",
        "prepush: plan floor owners · scripts/verify_changed.py (owner tests, non -x),"
        " scripts/rederive.py --check (integration pins) / --source-check (source derived gate),"
        " scripts/static_delta.py, scripts/check_sizes.py, scripts/check_comments.py,"
        " scripts/tip_stamps.py, tip-audit",
        "prepush: plan corpus-quality · skipped — bounded local prepush leaves the"
        " private-corpus run to make land-corpus",
        f"prepush: plan CI jobs · verify.yml: {', '.join(jobs) if jobs else 'not readable'}",
        f"prepush: plan not reproduced locally · {not_reproduced}; corpus-quality skipped",
        f"prepush: plan aggregator · {aggregator}",
        *(audit_lines or []),
        "prepush: dry-run — nothing ran; CI remains the gate",
    ]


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
    args = parser.parse_args(argv)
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
        audit_code, audit_lines = audit_workflows(root)
        for line in plan_lines(base, why, root=root, audit_lines=audit_lines):
            print(line)
        return audit_code
    print(f"prepush: base {base} ({why})")
    _jobs, not_reproduced, _aggregator = verify_parity(root)
    print(f"prepush: not reproduced locally · {not_reproduced}; corpus-quality skipped", flush=True)
    rows: list[tuple[str, int, str]] = []
    for name, action in (
        ("diff-check", lambda: diff_check(base, root, run)),
        ("docs-examples", lambda: docs_examples(root, run)),
    ):
        code, detail = action()
        rows.append((name, code, detail))
        print(f"prepush: {name:<14} · exit {code} · {detail}", flush=True)
    print(
        "prepush: corpus-quality · skipped · bounded local prepush leaves the private-corpus"
        " run to make land-corpus",
        flush=True,
    )
    started = time.monotonic()
    invoke = floor or read_only_floor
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
    red = [name for name, code, _detail in rows if code == RED]
    unmeasured = [name for name, code, _detail in rows if code == NOT_MEASURED]
    if red:
        print(
            f"prepush: red — {len(red)} stage(s) red ({', '.join(red)}); fix the red rows above."
            " Integration tips run uv run python scripts/rederive.py and commit; source PRs keep"
            " source-owned fixes and let integration/wave regenerate derived files."
        )
        if unmeasured:
            print(f"prepush: also NOT MEASURED: {', '.join(unmeasured)}")
        return RED
    if unmeasured:
        print(f"prepush: exit 2 — NOT MEASURED: {', '.join(unmeasured)}; no stage red")
        return NOT_MEASURED
    print(
        f"prepush: green — local floor and docs checks green against {base};"
        " CI-only work above was not run"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
