"""Generic CI setup families: installs, scratch databases, lake housekeeping, verdict re-raises.
Split from `scripts/explain_shape_steps.py` on 16 Dec when that file reached its 126/126 budget
and the nightly guards job added `Install ripgrep`; appended after the specific rules, so
first-match-wins order is unchanged. `SETUP` and `StepRule` live here so both halves read one
copy.
"""

from __future__ import annotations

from dataclasses import dataclass

# classify_run() returns this for a CI step that is declared setup, never a gate.
SETUP = "setup"


@dataclass(frozen=True)
class StepRule:
    """How one family of CI `run:` commands is classified."""

    pattern: str  # regex searched in the whitespace-flattened run text
    result: str  # a gate id, or SETUP
    reason: str  # why it is that gate, or why it is only setup


# Every generic setup family, in the order it is tried after the specific rules.
SETUP_RULES: tuple[StepRule, ...] = (
    StepRule(
        r"--ci-plan|tools\.test_visibility\.install_plan",
        SETUP,
        "computes verify-changed's backend install plan or witnesses its prerequisite install; "
        "judges no fact about the code under review",
    ),
    StepRule(
        r"\.cache/tdt-shards/shard-|\.cache/tdt-shards",
        SETUP,
        "writes the fallback shard manifest so the telemetry merge can join its run dir",
    ),
    StepRule(r"\bnpm ci\b", SETUP, "installs the locked node tree"),
    StepRule(r"npx playwright install", SETUP, "downloads the browsers the e2e steps drive"),
    StepRule(
        r"\bapt-get install\b.*\bripgrep\b|ripgrep-14\.1\.1-x86_64-unknown-linux-musl\.tar\.gz",
        SETUP,
        "installs the ripgrep binary the guards or selected tests need; ubuntu-latest ships none, "
        "so its absence is NOT MEASURED, not a fact about the code under review",
    ),
    StepRule(
        r"scripts/install_uv_ci\.sh",
        SETUP,
        "installs the pinned uv binary and selects the runner's Python 3.13; judges no fact",
    ),
    StepRule(r"uv sync|scripts/fetch_core_models\.py", SETUP, "locks env or fetches pinned models"),
    StepRule(
        r"docker run -d --name tdt-postgres|docker pull postgres:17",
        SETUP,
        "starts or pre-pulls the Postgres image a DB-needed shard or integration floor requires; "
        "ubuntu-latest has no service",
    ),
    StepRule(r"CREATE DATABASE", SETUP, "creates the disposable test database"),
    StepRule(r"scripts/migrate\.py", SETUP, "applies migrations to the disposable database"),
    StepRule(
        r"\bobserve (?:ingest|report|affected|pr-comment)\b|scripts/(?:mem_profile|test_value)\.py",
        SETUP,
        "the visibility lake and worth report: priming, reports; advisory, never blocks",
    ),
    StepRule(
        r"visibility\.duckdb|\bgh api\b|\bgh run download\b|\bgh workflow run\b",
        SETUP,
        "gh CLI housekeeping/dispatch: lake artifacts, the trial's nightly; judges nothing",
    ),
    StepRule(
        r"PYTHONPATH=\.|scripts/escape_rate\.py",
        SETUP,
        "prints the selector escape-rate over the lake; NOT MEASURED is an answer, never a gate",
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
