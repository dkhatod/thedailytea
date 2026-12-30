"""The CI-only gate rules: the nightly and merge-candidate steps a `run:` line classifies to.

Split from `scripts/explain_shape_steps.py` on 16 Dec, the way that file was split from
`explain_shapes.py`: it sat at its recorded 79/79 budget and the landing floor's two rules
(`make land-check`, `make land-suite`) needed room, so the CI-only gate block moved here rather
than the budget being raised. `explain_shape_steps.STEP_RULES` splices this tuple in before
`SETUP_RULES`, so first-match-wins order is unchanged: the specific gate rules still precede the
generic setup families.
"""

from __future__ import annotations

from explain_shape_setup import SETUP, StepRule  # pyrefly: ignore[missing-import]

# The CI-only families, in their original order after `make land-suite`/`make land-check`.
CI_STEP_RULES: tuple[StepRule, ...] = (
    StepRule(
        r"backend aggregate gate",
        "ci-aggregate",
        "the required aggregate check: all blocking jobs must be present and success",
    ),
    StepRule(r"\blint-imports\b", "ci-import-linter", "the layering contract, CI-only"),
    StepRule(
        r"scripts/layout_invariants\.py\b.*--fixtures",
        "ci-layout-invariants",
        "the canonical layout-invariant calibration, static job",
    ),
    StepRule(r"\bdeptry\b", "ci-deptry", "the dependency-declaration check"),
    StepRule(r"scripts/known_reds\.py", "ci-scripts-tests", "the frozen-red suite, run from CI"),
    StepRule(r"\bpip-audit\b", "ci-pip-audit", "the python advisory gate"),
    StepRule(
        r"scripts/verify_shard\.py",
        "verify-changed",
        "one shard of the selected backend tests under the observer, run from CI",
    ),
    StepRule(
        r"scripts/verify_changed\.py.*--static-only",
        "verify-static",
        "the scoped static stage of verify-changed's checks job, run from CI",
    ),
    StepRule(
        r"scripts/verify_changed\.py(?!.*--ci-plan)",
        "verify-changed",
        "the changed-path gate's whole-suite fallback, run from CI",
    ),
    StepRule(
        r"scripts/report\.py --check",
        "verify-static",
        "the report page drift check, static job",
    ),
    StepRule(r"\bschemathesis run\b", "ci-schemathesis", "the contract fuzzer"),
    StepRule(
        r"\bschemathesis_app\b",
        SETUP,
        "provisions, mints and drops the scratch database and cookie the fuzz step needs",
    ),
    StepRule(r"scripts/vulture_ratchet\.py", "ci-vulture-triage", "the dead-code ratchet"),
    StepRule(
        r"\buv run vulture\b.*--min-confidence 100",
        "verify-static",
        "whole-tree vulture @100, static job",
    ),
    StepRule(r"harness/bin/harness\.py scrub", "verify-docs", "whole-tree PII scrub, static job"),
    StepRule(r"\bzizmor@", "ci-zizmor", "the workflow linter"),
    StepRule(
        r"tools\.test_visibility\.ci_plan",
        "ci-docker-boot",
        "resolves the docker-boot job's path gate before any build or boot step runs",
    ),
    StepRule(r"docker compose --profile migrate", "ci-docker-boot", "explicit migrate step"),
    StepRule(r"docker compose --profile app up", "ci-docker-boot", "the stack the smoke grades"),
    StepRule(r"scripts/docker-smoke\.sh", "ci-docker-boot", "the smoke script itself"),
    StepRule(r"docker compose --profile app logs", SETUP, "failure evidence: ignores its own rc"),
    StepRule(r"npm run test:e2e", "ci-e2e", "the browser suite"),
    StepRule(r"npm run check\b", "verify-fast", "svelte-check, verify-fast's frontend half"),
    StepRule(r"\bnpm audit\b", "ci-audit", "the node advisory gate"),
    StepRule(r"\bruff check \.", "verify-fast", "CI spells out verify-fast's python half"),
    StepRule(r"harness\.py check --fail-on-seam", "verify-docs", "verify-docs' first line"),
    StepRule(
        r"pytest backend/tests harness/tests -q -m slow",
        "verify-full",
        "the slow Python lane, nightly only: the other half of the suite `coverage` leaves out",
    ),
)
