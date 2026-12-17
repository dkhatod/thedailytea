"""The census's hand adjudication for the `different` class: one class and reason per orphan.

Split out of `evidence/projection/census_classes.py` when the 167-line recorded budget met the
land-train and grab-probe rows: data, not an algorithm. `census_classes.CLASSES` merges this map
with the view/one-off rows; the criterion is `census.CRITERION`.
"""

from __future__ import annotations

DIFFERENT: dict[str, tuple[str, str]] = {
    # --- different: not a reader's report of a data population ------------------------------
    "scripts/probes/grab_probe.py": (
        "different",
        "source-grab instrument: per-source/per-stage timing, the worker path",
    ),
    "scripts/adr_index.py": ("different", "gate: ADR index proof; exit is the verdict"),
    "scripts/check_dead_names.py": (
        "different",
        "gate: triage table over an AST scan, exit 1 is verdict",
    ),
    "scripts/check_doc_citations.py": (
        "different",
        "gate: citations name code that is still there; exit is the verdict",
    ),
    "scripts/check_doc_freshness.py": ("different", "gate: stale-doc list; exit is the verdict"),
    "scripts/check_doc_headings.py": (
        "different",
        "gate: a doc that lost a heading; exit is the verdict",
    ),
    "scripts/check_search_truth.py": (
        "different",
        "gate: three halves of a repo-wide-search check; exit is the verdict",
    ),
    "scripts/check_perf.py": ("different", "gate: perf pin vs snapshot; exit is the verdict"),
    "scripts/check_sizes.py": ("different", "gate: over-budget rows; exit is the verdict"),
    "scripts/edition_reel/loop.py": ("different", "renders the edition reel (browser pages)"),
    "scripts/edition_reel/reel.py": ("different", "builds, serves and warms the edition reel"),
    "scripts/probes/compose_bench.py": (
        "different",
        "compose bench: median compose ms over a frozen pool on a throwaway DB",
    ),
    "scripts/probes/eval.py": ("different", "eval loop: scorecard, leaderboard, 10x ladder"),
    "scripts/probes/open_edition_probe.py": (
        "different",
        "browser probe: opens an edition in Chromium and writes performance samples",
    ),
    "scripts/probes/engine_ab.py": ("different", "composition A/B rig: shoots both editions"),
    "scripts/evidence.py": ("different", "resolves and prints an evidence path (CLI echo)"),
    "scripts/export_faces.py": (
        "different",
        "writes the reader's @font-face blocks and face variables from the style rows",
    ),
    "evidence/tier/counts.py": (
        "different",
        "gate: re-derives the tier counts and refuses a mismatch",
    ),
    "scripts/gen_schema_doc.py": ("different", "regenerates the DDL block of docs/schema.md"),
    "scripts/harness_docs.py": (
        "different",
        "gate: docs/harness/ has no second home; exit is the verdict",
    ),
    "scripts/instruments.py": (
        "different",
        "gate: every declared instrument must refuse a malformed input",
    ),
    "scripts/instance_curated_fonts.py": ("different", "builds font assets and the width table"),
    "scripts/law_check.py": ("different", "gate: law-rule statuses; exit is the verdict"),
    "scripts/ops.py": ("different", "driver of the morning page; the page is ops_page.py"),
    "scripts/pr_stack.py": ("different", "cuts three review branches and proves lossless (action)"),
    "scripts/quick.py": ("different", "driver of the quick page; the page is quick_page.py"),
    "scripts/quarantine.py": ("different", "writes a flaky test into quarantine.toml"),
    "scripts/repo_search.py": (
        "different",
        "wraps an external search binary; not a store projection",
    ),
    "scripts/run_drills.py": ("different", "fault-injection drill runner (test rig)"),
    "scripts/showcase_png.py": ("different", "composes and shoots one showcase page (render rig)"),
    "scripts/static_delta.py": (
        "different",
        "runs the four checks; the page is static_delta_page.py",
    ),
    "scripts/test_taxonomy.py": (
        "different",
        "measures the taxonomy; the page is test_taxonomy_report.py",
    ),
    "scripts/test_value.py": ("different", "measures test worth; the page is value_report.py"),
    "scripts/tests_cmd.py": ("different", "runs one pytest selection under memguard; summary echo"),
    "scripts/verify_changed.py": ("different", "gate runner: scoped gate composed of three pieces"),
    "scripts/verify_stages.py": ("different", "gate runner: runs a gate's stages"),
    "scripts/verdict.py": ("different", "driver of the verdict page; page is verdict_answer.py"),
    "scripts/vocab.py": ("different", "gate: make targets named by pages exist"),
    "harness/bin/harness.py": (
        "different",
        "CLI router for the harness recipes (check, friction, replay); prints only errors",
    ),
    "harness/core/capacity.py": ("different", "capacity mechanism; the page is capacity_report.py"),
    "harness/devx/worklog_lint.py": ("different", "gate: worklog §10 block rules"),
}
