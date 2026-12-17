"""The hand-adjudicated tables `evidence/projection/census.py` reads.

Split out of `census.py` when that module reached its recorded 929-line budget: the measuring
script and the hand tables grow for different reasons — a new module adds a CLASSES row and a
VIEW_GROUPS member, a new measurement grows the script — and a table that cannot gain a row
without a refactor is the wrong shape.

Nothing here is code. Every row is a decision a reader can check against the criterion in
`census.py::CRITERION`: `PAGE_TOOLS` the four tools a brief names and the modules each declares it
owns, `IR` the stored store each view reads (a pattern over the module's own code), `CLASSES` the
adjudicated class and reason of every page-orphan, `VIEW_GROUPS` the §4 grouping, `PAGE_HALVES`
the eight modules §6 splits by AST.
"""

from __future__ import annotations

from typing import TypedDict


#: The four page tools the brief names, and the .py modules each declares it owns. Data, one row per
#: tool; a declared-owned module enters the universe only if a leg finds it.
class PageTool(TypedDict):
    entry: str
    owns: list[str]
    shape: str


PAGE_TOOLS: dict[str, PageTool] = {
    "explain": {
        "entry": "scripts/explain.py",
        "owns": ["scripts/explain.py", "scripts/explain_brief.py"],
        "shape": "default brief, --map full, --from-log, --list; no --json",
    },
    "selftest": {
        "entry": "harness/core/selftest.py",
        "owns": ["harness/core/selftest.py", "harness/core/selftest_page.py"],
        "shape": "default brief, --full old page (--only, --manifest, --allow-dirty); no --json",
    },
    "tip-audit": {
        "entry": "scripts/tip_audit.py",
        "owns": [
            "scripts/tip_audit.py",
            "scripts/tip_inputs.py",
            "scripts/tip_stamps.py",
            "scripts/tip_stamps.json",
        ],
        "shape": "one line per wall · --require-tip · --record; wall page, certificates are a wall "
        "input",
    },
    "scorecard": {
        "entry": "harness/scorecard/__init__.py",
        "owns": [
            "harness/scorecard/__init__.py",
            "harness/scorecard/__main__.py",
            "harness/scorecard/facts.py",
            "harness/scorecard/capture.py",
            "harness/scorecard/worktree.py",
        ],
        "shape": "--json, --check, --md; reuses report_facts.py Cell/Row",
    },
}

#: Stored IR each page reads: store -> regex over code (quoted literal or import, not prose).
IR: dict[str, str] = {
    "reds": r"reds\.jsonl",
    "reviews": r"reviews\.jsonl",
    "receipts": r"receipts|run_root",
    "tip_stamps": r"tip_stamps",
    "taxonomy": r"test-taxonomy-queue|taxonomy",
    "facts": r"facts\.jsonl",
    "claims": r"claims\.jsonl",
    "parameter_proofs": r"parameter_proofs\.toml",
    "registry": r"selftest\.toml",
    "explain_tables": r"explain_targets|explain_gates|explain_non_gates|PROVENANCE",
    "settings_model": r"model_fields",
    "concepts": r"concepts\.(?:md|json)",
    "events": r"events\.jsonl|life_sources",
    "index_doc": r"composition-engine-operating\.md",
    "styles": r"curated/styles|styles/",
    "report_sources": r"harness/report/sources|report_facts|STUDIES\.md",
    "collected": r"collected\.json|openapi\.json|quarantine\.toml",
    "budgets": r"size_budgets\.json",
    "escalation": r"escalation_paths\.json|verdict_sources",
    "lanes_ledger": r"lanes_ledger|TDT_LANES_DIR|['\"]tea-lanes['\"]",
    "pins": r"reachable_pins\.json",
    "card_doc": r"HEAD_DOC\s*=",
    "visibility_lake": r"visibility\.duckdb|escape_scores|escape_totals",
}

#: Hand adjudication of every orphan: class + reason (see CRITERION in the module docstring).
CLASSES: dict[str, tuple[str, str]] = {
    # --- view: whole-store projection, bare `make <x>` --------------------------------------
    "scripts/adoption.py": ("view", "receipts lake -> per-session adoption rate"),
    "scripts/concepts.py": ("view", "docs/concepts.md ledger -> one row per concept"),
    "scripts/config_explain.py": ("view", "backend/app/config.py Settings -> one row per key"),
    "scripts/denominator.py": ("view", "instrument registry -> rate/population census"),
    "scripts/escape_rate.py": (
        "view",
        "selection_runs + land-suite truth runs -> the landing's escape rate",
    ),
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
    # --- different: not a reader's report of a data population ------------------------------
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
    "scripts/check_sizes.py": ("different", "gate: over-budget rows; exit is the verdict"),
    "scripts/edition_reel/loop.py": ("different", "renders the edition reel (browser pages)"),
    "scripts/edition_reel/reel.py": ("different", "builds, serves and warms the edition reel"),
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


#: The §4 grouping: the 23 view-orphans and the 4 page tools fall into 13 named views, each a query
#: over one store (or one index the tree already owns). `reads` are the tokens the doc's Reads
#: column must name; `modules` are the view-orphans (plus the 4 tool entries) folded in.
VIEW_GROUPS: dict[str, dict[str, list[str]]] = {
    "walls": {
        "reads": ["tip_stamps.json", "parameter_proofs.toml", "selftest.toml"],
        "modules": ["scripts/parameter_proofs.py", "scripts/tip_audit.py"],
    },
    "config": {"reads": ["backend/app/config.py"], "modules": ["scripts/config_explain.py"]},
    "census": {
        "reads": ["Makefile", "selftest.toml", "explain_*"],
        "modules": [
            "scripts/denominator.py",
            "scripts/toolbelt_card.py",
            "scripts/explain.py",
            "scripts/view.py",
            "harness/core/selftest.py",
        ],
    },
    "failures": {
        "reads": ["evidence/reds.jsonl", "evidence/reviews.jsonl"],
        "modules": ["scripts/reds.py", "scripts/escapes.py"],
    },
    "reviews": {"reads": ["evidence/reviews.jsonl"], "modules": ["scripts/reviews.py"]},
    "claims": {
        "reads": ["claims.jsonl", "tea-lanes"],
        "modules": ["harness/bin/claims.py", "scripts/lanes.py"],
    },
    "adoption": {
        "reads": ["receipts.jsonl"],
        "modules": [
            "scripts/adoption.py",
            "scripts/trial_report.py",
            "harness/core/capacity_report.py",
            "harness/session/report.py",
            "scripts/life.py",
        ],
    },
    "taxonomy": {
        "reads": ["test-taxonomy-queue.json"],
        "modules": ["scripts/test_taxonomy_report.py", "scripts/test_health.py"],
    },
    "index": {
        "reads": ["docs/concepts.md", "reachable_pins.json"],
        "modules": ["scripts/concepts.py", "scripts/reachable.py"],
    },
    "upkeep": {"reads": ["size_budgets.json"], "modules": ["scripts/upkeep.py"]},
    "facts": {"reads": ["evidence/facts.jsonl"], "modules": ["scripts/facts.py"]},
    "verdict": {"reads": ["escalation_paths.json"], "modules": ["scripts/verdict_answer.py"]},
    "report": {
        "reads": ["harness/report/sources"],
        "modules": ["scripts/report.py", "harness/scorecard/__init__.py"],
    },
    "escape-rate": {
        "reads": ["visibility.duckdb"],
        "modules": ["scripts/escape_rate.py"],
    },
}


#: The 8 page-half modules §6 splits by AST: renderer-function lines / other top-level logic
#: (functions + whole class spans) / module overhead (the remainder: imports, constants, blanks).
PAGE_HALVES: tuple[str, ...] = (
    "scripts/explain_brief.py",
    "harness/core/selftest_page.py",
    "scripts/test_taxonomy_report.py",
    "scripts/verdict_answer.py",
    "scripts/ops_page.py",
    "scripts/quick_page.py",
    "scripts/static_delta_page.py",
    "scripts/value_report.py",
)
