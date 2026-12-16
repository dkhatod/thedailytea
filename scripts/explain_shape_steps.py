"""How a CI step's `run:` text classifies: a gate id, or `SETUP` with why it judges nothing.

The sibling half of the shapes `scripts/explain.py` reads: `scripts/explain_shapes.py` holds
`SIGNATURES` (the log lines a saved log carries), this module holds `STEP_RULES` (what each CI
step's `run:` text means). Both live outside `scripts/explain_gates.py`, the gate catalogue, so
the catalogue keeps the facts and they keep the classification inputs.

They were one file until 16 Dec: `explain_shapes.py` reached its 202/202 budget and the nightly
Bombadil trial step needed a rule, so the CI-step family moved here rather than recording growth
in a file already at 100 % of its budget. The behaviour is unchanged and
`scripts/tests/test_explain.py` proves it: it censuses every workflow step against `STEP_RULES`,
goes red and names the step when one matches nothing, and pins the order (first match wins, so
the specific gate rules precede the generic setup families).

Adding a rule here is how a new CI step gets a gate instead of a silent pass.
"""

from __future__ import annotations

from explain_shape_setup import SETUP, SETUP_RULES, StepRule  # pyrefly: ignore[missing-import]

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
    StepRule(r"scripts/vulture_ratchet\.py", "ci-vulture-triage", "the dead-code ratchet"),
    StepRule(r"\bzizmor@", "ci-zizmor", "the workflow linter"),
    StepRule(r"docker compose --profile app up", "ci-docker-boot", "the stack the smoke grades"),
    StepRule(r"scripts/docker-smoke\.sh", "ci-docker-boot", "the smoke script itself"),
    StepRule(r"docker compose --profile app logs", SETUP, "failure evidence: ignores its own rc"),
    StepRule(r"npm run test:e2e", "ci-e2e", "the browser suite"),
    StepRule(r"npm run check\b", "verify-fast", "svelte-check, verify-fast's frontend half"),
    StepRule(r"\bnpm audit\b", "ci-audit", "the node advisory gate"),
    StepRule(r"\bruff check \.", "verify-fast", "CI spells out verify-fast's python half"),
    StepRule(r"harness\.py check --fail-on-seam", "verify-docs", "verify-docs' first line"),
    *SETUP_RULES,
)
