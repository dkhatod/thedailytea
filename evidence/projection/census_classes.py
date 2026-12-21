"""The census's hand adjudication table: class and reason per page-orphan.

Split out of `evidence/projection/census.py` when its 929-line budget took a new entry, then
split again when the table's own budget was met: the view rows live in
`census_classes_views.py`, the different rows in `census_classes_different.py`, and that
file's perf/probe rows in `census_classes_perf.py`; this module merges the three maps with the
one-off rows. Data, not an algorithm: `census.py` owns the derivation and the page and its
`CRITERION` names the classes; this module is only the table it reads.
"""

from __future__ import annotations

try:
    from evidence.projection.census_classes_different import DIFFERENT
    from evidence.projection.census_classes_perf import PERF_CLASSES
    from evidence.projection.census_classes_views import VIEW_CLASSES
except ModuleNotFoundError:  # imported bare with evidence/projection on sys.path
    from census_classes_different import DIFFERENT  # pyrefly: ignore[missing-import]
    from census_classes_perf import PERF_CLASSES  # pyrefly: ignore[missing-import]
    from census_classes_views import VIEW_CLASSES  # pyrefly: ignore[missing-import]

#: Hand adjudication of every orphan: class + reason (see CRITERION in the module docstring).
CLASSES: dict[str, tuple[str, str]] = {
    **VIEW_CLASSES,
    **DIFFERENT,
    **PERF_CLASSES,
    # --- one-off: argument query or one run's report ----------------------------------------
    "scripts/arm_trace.py": (
        "one-off",
        "argument (--lanes): scores the blind arm from git traces (branches, commits, records)",
    ),
    "scripts/brief_check.py": ("one-off", "argument (BRIEF=): one brief's premise rows"),
    "scripts/check_examples.py": ("one-off", "gate: every documented command runs once; row list"),
    "scripts/check_sizes_delta.py": ("one-off", "argument (BASE=, changed files) over check_sizes"),
    "scripts/context_map.py": ("one-off", "argument (REL=): context form for one repository path"),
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
    "scripts/static_delta_page.py": ("one-off", "one static-delta run's per-check rows"),
    "scripts/value_report.py": ("one-off", "one test-value run's rows (page half)"),
    "scripts/verify_commit.py": ("one-off", "argument (commit): one line per proof for one commit"),
    "scripts/verify_tally.py": ("one-off", "one fast-suite run: one line per test file"),
}
