"""How a CI step's `run:` text classifies: a gate id, or `SETUP` with why it judges nothing.

The sibling half of the shapes `scripts/explain.py` reads: `scripts/explain_shapes.py` holds
`SIGNATURES` (the log lines a saved log carries), this module holds `STEP_RULES` (what each CI
step's `run:` text means). Both live outside `scripts/explain_gates.py`, the gate catalogue, so
the catalogue keeps the facts and they keep the classification inputs.

They were one file until 16 Dec: `explain_shapes.py` reached its 202/202 budget and the nightly
Bombadil trial step needed a rule, so the CI-step family moved here rather than recording growth
in a file already at 100 % of its budget. On 16 Dec the same held here at 79/79: the landing
floor's two rules (`make land-check`, `make land-suite`) needed room, so the CI-only gate block
moved to `scripts/explain_shape_ci.py` and is spliced in before `SETUP_RULES` - the order is
unchanged. `scripts/tests/test_explain.py` proves it: it censuses every workflow step against
`STEP_RULES`, goes red and names the step when one matches nothing, and pins the order (first
match wins, so the specific gate rules precede the generic setup families).

Adding a rule here is how a new CI step gets a gate instead of a silent pass.
"""

from __future__ import annotations

from explain_shape_ci import CI_STEP_RULES  # pyrefly: ignore[missing-import]
from explain_shape_setup import SETUP, SETUP_RULES, StepRule  # pyrefly: ignore[missing-import]

# Every CI step's `run:` text, classified. First match wins, so the specific
# gate rules precede the generic setup families. A step that matches nothing is
# unclassified by design: the census test goes red and names it, which is how a
# future `bandit`/`deptry` step gets a decision instead of a silent pass.
STEP_RULES: tuple[StepRule, ...] = (
    StepRule(
        r"\bmake land-check\b",
        "ci-land-check",
        "the landing floor, run from CI: one verb instead of a re-spelled check list",
    ),
    StepRule(
        r"\bmake land-suite\b",
        "ci-land-suite",
        "the floor's full suite and receipt, run from CI on the merge candidate",
    ),
    StepRule(
        r"scripts/land_precheck\.py",
        "ci-land-suite",
        "writes the merged-tree precheck obligations evidence the land-suite receipt requires",
    ),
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
    *CI_STEP_RULES,
    *SETUP_RULES,
)
