"""The shapes that identify a gate, apart from what the gate is for.

Two inputs say *which* gate a thing is, and neither is a fact about a gate:

- **`SIGNATURES`** - the line shapes a saved log carries, each with the gate it
  belongs to. `scripts/explain.py --from-log` reads a log against these.
- **`STEP_RULES`** - how a CI step's `run:` text classifies: a gate id, or `SETUP`
  with the reason it judges nothing.

They live here, not in `scripts/explain_gates.py`, because that file is the
gate catalogue (what a red gate proves, costs, prevents) and the 2026-12-14
decision field grew it by a further 27 lines. Splitting the classification
inputs out keeps the catalogue under its budget instead of recording growth in
the file that holds the facts; the behaviour is unchanged and
`scripts/tests/test_explain.py` proves it.

Adding a shape here is how a new log line or a new CI step gets a gate instead of
a silent pass: the census test goes red and names it.
"""

from __future__ import annotations

from dataclasses import dataclass

# classify_run() returns this for a CI step that is declared setup, never a gate.
SETUP = "setup"


@dataclass(frozen=True)
class Signature:
    """A line shape in a saved log that identifies one gate's failure."""

    id: str  # rule id, what `make explain <id>` accepts
    gate: str  # the gate the signature belongs to
    rank: int  # 1 = worst; scan_log() prints lower ranks first
    pattern: str  # regex over the escape-stripped log; a `code` group names one match
    proves: str  # one line for the --from-log output
    unit: str = "line"  # what one distinct match is called when the log names it


@dataclass(frozen=True)
class StepRule:
    """How one family of CI `run:` commands is classified."""

    pattern: str  # regex searched in the whitespace-flattened run text
    result: str  # a gate id, or SETUP
    reason: str  # why it is that gate, or why it is only setup


# The lines a saved log carries. Ranks say what to read first: a static error
# masks everything after it (the tests never ran), so the static rules are 1-4,
# the size budget 5, then the test layers. A log with two reds shows both, worst
# first.
SIGNATURES: tuple[Signature, ...] = (
    Signature(
        id="ruff-error",
        gate="verify-static",
        rank=1,
        pattern=r"(?m)^(?P<code>[A-Z]{1,4}\d{3,5})\b",
        proves="a ruff rule fired; the code starts the line once colour is stripped",
        unit="code",
    ),
    Signature(
        id="ruff-format",
        gate="verify-static",
        rank=2,
        pattern=r"(?m)^(?:unformatted: File would be reformatted|Would reformat: )",
        proves="ruff format --check found a file it would rewrite",
    ),
    Signature(
        id="pyrefly-error",
        gate="verify-static",
        rank=3,
        pattern=r"(?m)^(?:ERROR|WARNING) .*\[(?P<code>[a-z][a-z0-9-]+)\]",
        proves="pyrefly named a type error, with its rule in brackets",
        unit="rule",
    ),
    Signature(
        id="vulture-dead-code",
        gate="verify-static",
        rank=4,
        pattern=(
            r"(?m)^(?P<code>\S+\.py:\d+): unused "
            r"(?:function|variable|import|parameter|class|method) "
        ),
        proves="vulture at 100% found code no path can reach",
        unit="location",
    ),
    Signature(
        id="size-budget",
        gate="check-sizes",
        rank=5,
        pattern=r"(?m)^size: (?P<code>\S+\.py): \d+ lines, ",
        proves="a file is over its recorded line budget",
        unit="file",
    ),
    Signature(
        id="pytest-failed",
        gate="verify-fast",
        rank=6,
        pattern=r"(?m)^FAILED (?P<code>\S+\.py)",
        proves="pytest's short summary named a failing test",
        unit="file",
    ),
    Signature(
        id="vitest-failed",
        gate="verify-full",
        rank=7,
        pattern=r"(?m)^\s*FAIL\s+(?:\|[a-z]+\|\s+)?(?P<code>\S+\.test\.ts)",
        proves="vitest named a failing test file",
        unit="file",
    ),
)


# Every CI step's `run:` text, classified. First match wins, so the specific
# gate rules precede the generic setup families. A step that matches nothing is
# unclassified by design: the census test goes red and names it, which is how a
# future `bandit`/`deptry` step gets a decision instead of a silent pass.
STEP_RULES: tuple[StepRule, ...] = (
    StepRule(
        r"scripts/tip_audit\.py.*--require-tip",
        "tip-audit",
        "refuses a certificate read at another tree — the check that stops a stale number "
        "being quoted",
    ),
    StepRule(r"\bobserve run\b.*\bpytest\b", "verify-fast", "the fast suite under the observer"),
    StepRule(
        r"\bobserve run\b.*\bvitest\b", "verify-full", "the frontend suite under the observer"
    ),
    StepRule(r"\bmake drills\b", "drills", "the drill target, run from CI"),
    StepRule(r"scripts/run_drills\.py", "drills", "the drill script, run from CI"),
    StepRule(r"\bmake docs-drift\b", "docs-drift", "the drift target, run from CI"),
    StepRule(r"\bmake test-env-stripped\b", "test-env-stripped", "the env-stripped target"),
    StepRule(
        r"\bmake bombadil-sources\b",
        "bombadil-sources",
        "the Bombadil trial on the source-settings card, nightly only",
    ),
    # Before the generic `uv sync` rule: the sabotage step syncs inside the
    # detached worktree it mutates, and its gate is the mutation, not the install.
    StepRule(r"\bmake sabotage\b", "sabotage", "the sabotage target, run from CI in a worktree"),
    StepRule(r"\bmake flake-test\b", "flake-test", "the flake hunt's --selftest, run from CI"),
    # Its own step in the guards job, and it reads the instruments rather than the product: a red
    # names a tool that stopped answering or stopped refusing. `selftest` is a declared non-gate in
    # the census for exactly that reason, so the step judges no fact about the code under review.
    StepRule(
        r"\bmake selftest\b",
        SETUP,
        "runs the instrument registry, so a red names a tool that stopped answering or refusing, "
        "not a fact about the code under review (the census declares `selftest` a non-gate)",
    ),
    StepRule(r"\bdeptry\b", "ci-deptry", "the dependency-declaration check"),
    StepRule(r"scripts/known_reds\.py", "ci-scripts-tests", "the frozen-red suite, run from CI"),
    StepRule(r"\bpip-audit\b", "ci-pip-audit", "the python advisory gate"),
    StepRule(r"\bschemathesis run\b", "ci-schemathesis", "the contract fuzzer"),
    StepRule(
        r"\bschemathesis_app\b",
        SETUP,
        "provisions, mints and drops the scratch database and cookie the fuzz step needs",
    ),
    StepRule(r"--min-confidence 60", "ci-vulture-triage", "the dead-code ratchet"),
    StepRule(r"\bzizmor@", "ci-zizmor", "the workflow linter"),
    StepRule(r"docker compose --profile app up", "ci-docker-boot", "the stack the smoke grades"),
    StepRule(r"scripts/docker-smoke\.sh", "ci-docker-boot", "the smoke script itself"),
    StepRule(r"docker compose --profile app logs", SETUP, "failure evidence: ignores its own rc"),
    StepRule(r"npm run test:e2e", "ci-e2e", "the browser suite"),
    StepRule(r"npm run check\b", "verify-fast", "svelte-check, verify-fast's frontend half"),
    StepRule(r"\bnpm audit\b", "ci-audit", "the node advisory gate"),
    StepRule(r"\bruff check \.", "verify-fast", "CI spells out verify-fast's python half"),
    StepRule(r"harness\.py check --fail-on-seam", "verify-docs", "verify-docs' first line"),
    StepRule(r"\bnpm ci\b", SETUP, "installs the locked node tree"),
    StepRule(r"npx playwright install", SETUP, "downloads the browsers the e2e steps drive"),
    StepRule(r"\buv sync\b", SETUP, "installs the locked python environment"),
    StepRule(r"CREATE DATABASE", SETUP, "creates the disposable test database"),
    StepRule(r"scripts/migrate\.py", SETUP, "applies migrations to the disposable database"),
    StepRule(
        r"\bobserve (?:ingest|report|affected|pr-comment)\b",
        SETUP,
        "the visibility lake: reports, ingestion, PR comments; a report never judges",
    ),
    StepRule(
        r"visibility\.duckdb|\bgh api\b|\bgh run download\b",
        SETUP,
        "lake housekeeping: finds, downloads, merges and prunes the accumulated lake",
    ),
    StepRule(
        r"PYTHONPATH=harness/bin", SETUP, "computes the selector shadow escapes; writes a row"
    ),
    StepRule(r"^if \[", SETUP, "conditional housekeeping: exits 0 with nothing to do"),
    # The verdict steps used to start `gate_rc=0`; since 13 Dec they start by reading an env var
    # that may be unset, so the old anchor stopped matching and the census named them -- which is
    # the census working. Both shapes are accepted: `gate_rc=` and `gate_rc=$(printenv …)`.
    # No `^` anchor: the step's `run:` starts with a comment explaining why a missing rc fails, so
    # the assignment is on the second line. The old anchored rule stopped matching when that
    # comment was added and the census named both verdict steps -- the census working.
    StepRule(
        r"\bgate_rc=",
        SETUP,
        "re-raises the observed rcs the gate steps wrote; it judges nothing itself",
    ),
    StepRule(
        r"^\s*rc=",
        SETUP,
        "re-raises the observed rcs the gate steps wrote; it judges nothing itself",
    ),
)
