#!/usr/bin/env python3
"""The census's hand adjudication table: every page-orphan's class and the reason it got it.

Split out of `evidence/projection/census.py` (at its 929-line recorded budget, whose debt reason
says "split it if it grows") when `make land-train` added a row: data, not an algorithm, and the
census docstring already treats the table as the auditable half. The `different` rows live in
`census_classes_different.py` (split at this file's 167-line recorded budget when the land-train and
grab-probe rows landed together); `CLASSES` merges both, and the criterion the classes refer to
(view / one-off / different) is `census.CRITERION`.
"""

from __future__ import annotations

try:
    from evidence.projection.census_classes_different import DIFFERENT
except ModuleNotFoundError:  # imported bare with evidence/projection on sys.path
    from census_classes_different import DIFFERENT  # pyrefly: ignore[missing-import]

#: Hand adjudication of every orphan: class + reason (see CRITERION in the module docstring).
CLASSES: dict[str, tuple[str, str]] = {
    # --- view: whole-store projection, bare `make <x>` --------------------------------------
    "scripts/adoption.py": ("view", "receipts lake -> per-session adoption rate"),
    "scripts/concepts.py": ("view", "scripts/concepts.json ledger -> one row per concept"),
    "scripts/config_explain.py": ("view", "backend/app/config.py Settings -> one row per key"),
    "scripts/denominator.py": ("view", "instrument registry -> rate/population census"),
    "scripts/escapes.py": (
        "view",
        "reds + reviews ledgers and git -> the escapes-per-landed-gate reading",
    ),
    "scripts/facts.py": ("view", "evidence/facts.jsonl -> one row per fact"),
    "scripts/parameter_proofs.py": ("view", "proofs registry + selftest -> per-number proof"),
    "scripts/life.py": ("view", "claims + receipts + events.jsonl -> lifecycle numbers"),
    "scripts/report.py": ("view", "seven facts from harness/report/sources -> the report page"),
    "scripts/test_health.py": ("view", "taxonomy queue + collected.json -> test health"),
    "scripts/test_taxonomy_report.py": ("view", "taxonomy queue -> the deletion-queue page"),
    "scripts/trial_report.py": ("view", "receipts lake -> per-session trial rows"),
    "scripts/upkeep.py": ("view", "git log + import graph + budgets -> maintainability ranking"),
    "scripts/verdict_answer.py": ("view", "verdict rows -> the verdict page (split page module)"),
    "harness/core/capacity_report.py": ("view", "receipts lake -> per-command-class p50/p95"),
    "harness/session/report.py": ("view", "session lake -> aggregate"),
    "harness/bin/claims.py": ("view", "claims.jsonl -> the claims page"),
    "scripts/lanes.py": (
        "view",
        "the shared lane ledger (tea-lanes) -> lanes page (0 print calls)",
    ),
    "scripts/reachable.py": (
        "view",
        "module graph + reachable_pins.json -> reachability table (rows via report_lines)",
    ),
    "scripts/reds.py": ("view", "evidence/reds.jsonl -> the failures page"),
    "scripts/reviews.py": ("view", "evidence/reviews.jsonl -> the reviews page"),
    "scripts/toolbelt_card.py": ("view", "explain_tables PROVENANCE -> the toolbelt card"),
    "scripts/view.py": (
        "view",
        "the one read verb: views as data (explain/Makefile -> census, claims.jsonl -> claims, "
        "tip_stamps/parameter_proofs/selftest -> walls, reds/reviews -> failures)",
    ),
    # --- one-off: argument query or one run's report ----------------------------------------
    "scripts/arm_trace.py": (
        "one-off",
        "argument (--lanes): scores the blind arm from git traces (branches, commits, records)",
    ),
    "scripts/brief_check.py": ("one-off", "argument (BRIEF=): one brief's premise rows"),
    "scripts/check_examples.py": ("one-off", "gate: every documented command runs once; row list"),
    "scripts/check_sizes_delta.py": ("one-off", "argument (BASE=, changed files) over check_sizes"),
    "scripts/cost.py": ("one-off", "argument query: prices one pytest command from the lake"),
    "scripts/cover.py": ("one-off", "argument (DAY, FRAME): one front's bands and rung"),
    "scripts/defect_replay.py": ("one-off", "one replay run over git history's fix: commits"),
    "scripts/flake_hunt.py": ("one-off", "one repeat-run measurement of a test-file selection"),
    "scripts/impact.py": ("one-off", "argument (FILE/branch): reverse import closure query"),
    "scripts/judge.py": ("one-off", "argument (PLAN=): the critic's numbers for one stored plan"),
    "scripts/land_check.py": ("different", "gate runner: land-check sequences the existing verbs"),
    "scripts/land_train.py": (
        "different",
        "batch lander: land-train merges k reviewed-clean branches with one land-suite at the tip",
    ),
    "scripts/land_gate.py": ("one-off", "one static-gate run at a merge sha, recorded to the lake"),
    "scripts/mem_profile.py": ("one-off", "argument query: prices one selection's memory"),
    "scripts/measure.py": ("one-off", "argument (TERM=) over the measure index (INDEX_DOC)"),
    "scripts/mutation_probe.py": ("one-off", "one mutation run's detection report"),
    "scripts/owns.py": ("one-off", "argument (TERM=) over the ownership index"),
    "scripts/reap.py": ("one-off", "live query of the process table; kills only on request"),
    "scripts/sabotage.py": ("one-off", "one mutation wall run's guard table"),
    "harness/scenarios/run.py": ("one-off", "one scenarios wall run's case table"),
    "scripts/static_changed.py": ("one-off", "argument (base) -> the changed-file query"),
    "scripts/ops_page.py": ("one-off", "the five sections of one `make ops` run (page half)"),
    "scripts/page_end.py": ("one-off", "argument (PLAN=): the page-end funnel for one stored plan"),
    "scripts/piped.py": (
        "one-off",
        "argument (--since/--until/--path) query over the receipts lake -> the piped fraction; "
        "no make target",
    ),
    "scripts/quick_page.py": ("one-off", "one row per stage of one `make quick` run (page half)"),
    "scripts/static_delta_page.py": (
        "one-off",
        "one static-delta run's per-check rows (page half)",
    ),
    "scripts/value_report.py": ("one-off", "one test-value run's rows (page half)"),
    "scripts/verify_commit.py": ("one-off", "argument (commit): one line per proof for one commit"),
    "scripts/verify_tally.py": ("one-off", "one fast-suite run: one line per test file"),
    **DIFFERENT,
}
