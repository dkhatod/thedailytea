#!/usr/bin/env python3
"""Re-derive the P4 page census from the tree: the population, the criterion, the classes, the IR.

**The population (exhaustive over Makefile-named printers, not hand-narrowed).** A non-test, tracked
module under `scripts/`, `harness/` or `evidence/` is in the universe when it is either of:

* `renderer`  -- it defines a page renderer by name: a top-level `render`, `render_*` or `page`
  function, or a `Page.render_md` / `render_html` method;
* `printer`   -- a Makefile recipe names it (by path or `-m`) and it has no renderer. It is a make
  entry point that prints its report some other way (`print`, `report_lines`, `evaluate`, `block`).
  **No call-site threshold**: the `print(` count is recorded in `prints` as measured data, never a
  gate, so `scripts/judge.py` and `scripts/page_end.py` (4 call sites each) are in, not skipped.

Both legs are needed and nothing else is: the previous `residual` declaration (`scripts/lanes.py`,
`scripts/reachable.py`, which print through `lanes_leases` / `report_lines`) is gone because the
printer leg now reaches both -- they are named by `make lanes` and `make reachable`.

**The one carved-out path is `harness/bin/tdt_test_visibility/` (70 modules).** It is a tooling
package, not a set of pages: no Makefile recipe names it (the recipes reach it through
`harness/bin/observe`: `test-visible`, `visibility-report`, `visibility-ingest`, `mttc`), and its 6
renderer-named modules (`render_markdown.py`, `summary.py`, `vtsummary.py`, `mttc.py`,
`progress.py`, `resume.py`) are that tool's own terminal/markdown formatters over its SQLite lake,
not pages a reader opens over this repo's stores.

The four *page tools* are declared data (`PAGE_TOOLS`: explain, selftest, tip-audit, scorecard and
the `.py` modules each declares it owns -- 12 of them). A declared-owned module is a tool module
only when a leg above finds it; `owned_not_in_universe` in the JSON names the ones that no leg
finds, so "the tool modules" in any report is what the legs found, never the declaration. Every
other universe module is a *page-orphan* and carries a hand adjudication (`CLASSES`) with its
reason -- data, not an algorithm, so the split is auditable.

**The criterion (view vs one-off vs different).** Applied by hand under the rules below; a label is
a judgement and the report states how many flips move the bar.

* `view`      -- the whole population of one stored IR/index, printed with no required argument
  (bare `make <x>`); every reader gets the same rows from the same store.
* `one-off`   -- either (a) an argument-parameterised query over the same lake/index (`TERM=`,
  `BASE=`, `FILE=`, `DAY=`, a commit sha, a brief path), or (b) a report of one run/selection's
  measurement (one stage list, one delta, one replay, one mutation run), not a stored population.
* `different` -- not a reader's report of a data population: a gate's diagnostic (exit code is the
  verdict; only failures/rows of a run), a mutation or asset build (writes branches, fonts, toml),
  a doc generator, a driver/mechanism whose page lives in another module, or a CLI echo (a path).

Run: `uv run python evidence/projection/census.py` (writes evidence/projection/census.json).
"""

from __future__ import annotations

import ast
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.core import proc  # noqa: E402

CRITERION = {
    "view": "whole population of one stored IR/index, printed with no required argument (bare "
    "`make <x>`); every reader gets the same rows from the same store",
    "one-off": "an argument-parameterised query over the same lake/index (TERM=, BASE=, FILE=, "
    "DAY=, a sha, a brief path, a --since/--until window), or a report of one run/selection's "
    "measurement",
    "different": "not a reader's report of a data population: gate diagnostic (exit code is the "
    "verdict), mutation/asset build, doc generator, driver whose page is another module, CLI echo",
}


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

#: The gate `explain` measures for the one-gate page, named so the doc can quote it.
EXPLAIN_GATE = "sabotage"

#: Page byte baselines `census.py` does not re-run, recorded from clean worktrees at the doc's
#: header sha: `explain` is re-measured live by `measure_pages`; only `tip-audit` (413 B,
#: 70 checks) is exact where the tree is clean; **four** entries below are **observed ranges
#: across clean worktrees** and **two** are **path-printing** (store a constant plus a path
#: factor). `scorecard` reads `harness-local/` worklogs (the 8 600 floor assumes a coworktree
#: clean worktree that carries `harness-local/`; a bare `git worktree add` gives 7 904 B, below
#: the floor), `quick` ~15 s and `selftest` (~60 s) move with red rows and timings (quick
#: 35 935/36 336 B, selftest brief 636/743-858 B, `--full` 4 842-5 067 B). `test-taxonomy
#: --report` and `test_value --report`'s refusal print the repo path and nothing else that moves:
#: store `fixed` = bytes minus the printed path and `path_factor` = how many times the path is
#: printed, so expected bytes in any clean worktree are `fixed + path_factor * len(str(ROOT))`
#: (recorded observations: 2 197 + 2 * 19 = 2 235 B and 2 197 + 2 * 23 = 2 243 B; 442 + 1 * 19 = 461
#: B and 442 + 1 * 23 = 465 B). Caveat: worklogs, host timings and red rows move the ranged entries
#: between clean worktrees of the same sha.
RECORDED_BASELINES: dict[str, object] = {
    "selftest brief": {"min": 630, "max": 858},
    "selftest full": {"min": 4702, "max": 5067},
    "tip-audit": 413,
    "tip-audit checks": 70,
    "scorecard json": {"min": 8600, "max": 8710},
    "test-taxonomy report": {"fixed": 2197, "path_factor": 2},
    "quick": {"min": 35900, "max": 36400},
    "value-report refusal": {"fixed": 442, "path_factor": 1},
}


class SplitRow(TypedDict):
    """One §6 page-half module's AST line split: totals, spans and the function names."""

    module: str
    total: int
    render: int
    logic: int
    overhead: int
    render_functions: list[str]
    logic_functions: list[str]
    render_spans: dict[str, int]
    logic_spans: dict[str, int]


class SplitSums(TypedDict):
    """The §6 page-half columns summed over `SplitRow`s."""

    total: int
    render: int
    logic: int
    overhead: int


class LineSplit(TypedDict):
    """`line_split()`'s answer: one row per page-half module, plus the column sums."""

    modules: list[SplitRow]
    sum: SplitSums


def _span(node: ast.stmt) -> int:
    """A statement's line count. `ast.parse` fills `end_lineno` for every node it returns."""
    if node.end_lineno is None:
        raise SystemExit(
            f"{type(node).__name__} at line {node.lineno}: this parsed AST has no end_lineno"
        )
    return node.end_lineno - node.lineno + 1


def _line_spans(tree: ast.Module) -> tuple[list[tuple[str, int]], list[tuple[str, int]]]:
    """Renderer-function spans and the other top-level logic spans (functions + class spans)."""
    render_names = set(page_functions(tree))
    render: list[tuple[str, int]] = []
    logic: list[tuple[str, int]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            span = _span(node)
            (render if node.name in render_names else logic).append((node.name, span))
        elif isinstance(node, ast.ClassDef):
            span = _span(node)
            inner = 0
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    key = f"{node.name}.{item.name}"
                    if key in render_names:
                        got = _span(item)
                        render.append((key, got))
                        inner += got
            logic.append((node.name, span - inner if inner else span))
    return render, logic


def _render_lines(rel: str) -> int:
    tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
    render, _ = _line_spans(tree)
    return sum(span for _, span in render)


def line_split() -> LineSplit:
    """The §6 deletion-line split: per page-half module and its sum, straight from the AST."""
    rows: list[SplitRow] = []
    for rel in PAGE_HALVES:
        text = (ROOT / rel).read_text(encoding="utf-8")
        render, logic = _line_spans(ast.parse(text))
        r = sum(span for _, span in render)
        m = sum(span for _, span in logic)
        total = len(text.splitlines())
        rows.append(
            {
                "module": rel,
                "total": total,
                "render": r,
                "logic": m,
                "overhead": total - r - m,
                "render_functions": [name for name, _ in render],
                "logic_functions": [name for name, _ in logic],
                "render_spans": dict(render),
                "logic_spans": dict(logic),
            }
        )
    sums: SplitSums = {
        "total": sum(row["total"] for row in rows),
        "render": sum(row["render"] for row in rows),
        "logic": sum(row["logic"] for row in rows),
        "overhead": sum(row["overhead"] for row in rows),
    }
    return {"modules": rows, "sum": sums}


def fold_split(orphans: list[Candidate], split: LineSplit) -> dict[str, object]:
    """The §6 fold table: what is foldable, what stays, by the same AST spans."""
    rows = {row["module"]: row for row in split["modules"]}
    renderer_views = [c for c in orphans if c.cls == "view" and c.found_by == "renderer"]
    tools = ("scripts/explain.py", "scripts/tip_audit.py", "harness/scorecard/__init__.py")
    tool_renderers = {mod: _render_lines(mod) for mod in tools}
    views_render = sum(_render_lines(c.module) for c in renderer_views)
    taxonomy = rows["scripts/test_taxonomy_report.py"]
    explain_brief = rows["scripts/explain_brief.py"]
    selftest_page = rows["harness/core/selftest_page.py"]
    different = [c for c in orphans if c.cls == "different" and c.functions]
    one_off_halves: list[SplitRow] = [
        row for row in split["modules"] if CLASSES.get(row["module"], ("", ""))[0] == "one-off"
    ]
    total = (
        views_render
        + (taxonomy["total"] - taxonomy["render"])
        + explain_brief["total"]
        + selftest_page["render"]
        + sum(tool_renderers.values())
    )
    return {
        "views": {"modules": len(renderer_views), "render": views_render},
        "taxonomy_nonrender": taxonomy["total"] - taxonomy["render"],
        "explain_brief": explain_brief["total"],
        "selftest_page_render": selftest_page["render"],
        "tool_renderers": {**tool_renderers, "sum": sum(tool_renderers.values())},
        "total": total,
        "distinct": len(renderer_views) + 1 + 1 + len(tools),
        "page_formatting_logic": split["sum"]["logic"] - rows["scripts/verdict_answer.py"]["logic"],
        "different_renderers": {
            "modules": len(different),
            "render": sum(_render_lines(c.module) for c in different),
        },
        "one_off_halves": {
            "modules": len(one_off_halves),
            "total": sum(row["total"] for row in one_off_halves),
            "render": sum(row["render"] for row in one_off_halves),
        },
    }


def wall_input_counts(universe: set[str]) -> dict[str, object]:
    """Each validation wall's input-set size, membership and how many universe modules sit in it."""
    from scripts import tip_audit, tip_inputs  # after ROOT is on sys.path

    out: dict[str, object] = {}
    union: set[str] = set()
    for wall in tip_audit.WALLS:
        paths = set(tip_inputs.wall_inputs(wall.command, wall.declared, ROOT))
        union |= paths
        out[wall.name] = {
            "paths": len(paths),
            "universe": len(universe & paths),
            "command": wall.command,
            "declared": sorted(wall.declared),
            "path_list": sorted(paths),
        }
    out["universe_in_any"] = len(universe & union)
    return out


def _view_label(module: str, tool_entries: dict[str, str]) -> str:
    """The doc's label for a §4 module: the tool name for a tool entry, else its short stem."""
    if module in tool_entries:
        return tool_entries[module]
    rel = module.removesuffix(".py")
    parts = rel.split("/")
    if parts[0] == "scripts":
        return "/".join(parts[1:])
    if parts[0] == "harness":
        if len(parts) > 2 and parts[1] in ("core", "bin"):
            return "/".join(parts[2:])
        return "/".join(parts[1:])
    return rel


def view_groups(orphans: list[Candidate]) -> dict[str, object]:
    """The §4 grouping, checked against the census classes and the four tool entries."""
    tool_entries = {tool["entry"]: name for name, tool in PAGE_TOOLS.items()}
    by_mod = {c.module: c for c in orphans}
    groups: dict[str, object] = {}
    seen: list[str] = []
    for name, group in VIEW_GROUPS.items():
        labels: list[str] = []
        for mod in group["modules"]:
            if mod in tool_entries:
                pass
            elif mod not in by_mod:
                raise SystemExit(f"VIEW_GROUPS.{name} names {mod}, not a page-orphan or tool entry")
            elif by_mod[mod].cls != "view":
                raise SystemExit(
                    f"VIEW_GROUPS.{name} names {mod}, classed {by_mod[mod].cls!r}, not view"
                )
            labels.append(_view_label(mod, tool_entries))
            seen.append(mod)
        groups[name] = {
            "reads": list(group["reads"]),
            "modules": list(group["modules"]),
            "labels": labels,
            "folded": len(group["modules"]),
        }
    expected = {c.module for c in orphans if c.cls == "view"} | set(tool_entries)
    if len(seen) != len(set(seen)):
        raise SystemExit("VIEW_GROUPS lists a module twice")
    if set(seen) != expected:
        missing = sorted(expected - set(seen))
        extra = sorted(set(seen) - expected)
        raise SystemExit(f"VIEW_GROUPS misses {missing} / adds {extra}")
    return {"count": len(groups), "groups": groups}


def flag_count(flag: str) -> int:
    """How many tracked scripts/harness modules declare `add_argument("<flag>"`."""
    ran = proc.run(
        ["git", "grep", "-l", "-F", f'add_argument("{flag}"', "--", "scripts", "harness"], cwd=ROOT
    )
    return len(ran.stdout.split())


def measure_pages() -> dict[str, object]:
    """Re-measure the cheap deterministic page baselines (`explain`) and its catalogue header."""
    bytes_out: dict[str, int] = {}
    brief = ""
    for key, args in (
        ("explain brief", []),
        ("explain map", ["--map"]),
        ("explain one gate", [EXPLAIN_GATE]),
    ):
        ran = proc.run([sys.executable, "scripts/explain.py", *args], cwd=ROOT, timeout=60)
        if ran.code != 0:
            raise SystemExit(f"explain.py {args} exited {ran.code}: {ran.stderr.strip()}")
        bytes_out[key] = len(ran.stdout.encode("utf-8"))
        if key == "explain brief":
            brief = ran.stdout
    catalogue: dict[str, int] = {}
    found = re.search(
        r"(\d+) gates · (\d+) make targets · (\d+) with an entry · (\d+) alias · "
        r"(\d+) declared non-gate · (\d+) unclassified",
        brief,
    )
    if found:
        keys = ("gates", "targets", "with_entry", "aliases", "non_gate", "unclassified")
        catalogue = dict(zip(keys, (int(g) for g in found.groups()), strict=True))
    return {"bytes": bytes_out, "explain_catalogue": catalogue}


@dataclass
class Candidate:
    module: str
    found_by: str
    functions: list[str] = field(default_factory=list)
    prints: int = 0
    targets: list[str] = field(default_factory=list)
    importers: list[str] = field(default_factory=list)
    ir: list[str] = field(default_factory=list)
    lines: int = 0
    tool: str = ""
    cls: str = ""
    why: str = ""


def makefile_targets() -> dict[str, list[str]]:
    text = (ROOT / "Makefile").read_text(encoding="utf-8")
    out: dict[str, list[str]] = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^([A-Za-z0-9_.-]+):(?:\s|$)", line)
        if m and not line.startswith("\t"):
            cur = m.group(1)
            out.setdefault(cur, [])
        elif line.startswith("\t") and cur:
            out[cur].append(line.strip())
    return out


def page_functions(tree: ast.Module) -> list[str]:
    names: list[str] = []
    wanted = re.compile(r"^(render|render_[a-z0-9_]+|page)$")
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and wanted.match(node.name):
            if node.returns is not None or any(isinstance(x, ast.Return) for x in ast.walk(node)):
                names.append(node.name)
        elif isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and re.match(r"^render_(md|html)$", item.name):
                    names.append(f"{node.name}.{item.name}")
    return names


def invoked_by_makefile(targets: dict[str, list[str]], tracked: set[str]) -> dict[str, set[str]]:
    """module rel path -> the Makefile targets that name it (by path, or via `-m`)."""
    out: dict[str, set[str]] = {}
    for target, recipe in targets.items():
        for line in recipe:
            for m in re.finditer(r"([\w./-]+\.py)\b", line):
                if m.group(1) in tracked:
                    out.setdefault(m.group(1), set()).add(target)
            for m in re.finditer(r"-m\s+([\w.]+)", line):
                mod = m.group(1).replace(".", "/") + ".py"
                if mod in tracked:
                    out.setdefault(mod, set()).add(target)
                elif mod.replace(".py", "/__main__.py") in tracked:
                    out.setdefault(mod.replace(".py", "/__main__.py"), set()).add(target)
    return out


def import_edges(files: list[Path]) -> dict[str, set[str]]:
    by_stem: dict[str, str] = {}
    for p in files:
        rel = str(p.relative_to(ROOT))
        by_stem[p.stem] = rel
        by_stem[".".join(p.relative_to(ROOT).with_suffix("").parts)] = rel
    out: dict[str, set[str]] = {}
    for p in files:
        rel = str(p.relative_to(ROOT))
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        deps: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name in by_stem:
                        deps.add(by_stem[a.name])
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module in by_stem:
                    deps.add(by_stem[node.module])
                for a in node.names:
                    key = f"{node.module}.{a.name}"
                    if key in by_stem:
                        deps.add(by_stem[key])
        out[rel] = deps
    return out


def module_hits(rel: str, recipe: list[str]) -> bool:
    body = " ".join(recipe)
    stem = Path(rel).stem
    dotted = ".".join(Path(rel).with_suffix("").parts)
    return bool(
        rel in body
        or re.search(rf"(?<![A-Za-z0-9_-]){re.escape(stem)}\.py", body)
        or f"-m {dotted}" in body
    )


def consumers(needle: str) -> dict[str, object]:
    """Files naming `needle`, split code / docs / tests / records, by `git grep -l`."""
    ran = proc.run(["git", "grep", "-l", "-E", needle, "--", "."], cwd=ROOT)
    files = str(ran.stdout).split()
    buckets: dict[str, list[str]] = {"code": [], "docs": [], "tests": [], "records": []}
    for f in files:
        if f in {
            "docs/projection-layer-design.md",
            "scripts/tests/test_projection_census.py",
        } or f.startswith("evidence/projection/"):
            # the census, its pinning test and the doc describing it are not consumers
            continue
        if f.startswith("docs/") or (f.endswith(".md") and not f.startswith("evidence/")):
            buckets["docs"].append(f)
        elif "/tests/" in f or f.startswith("scripts/tests") or "test_" in Path(f).name:
            buckets["tests"].append(f)
        elif f.startswith("evidence/") or f.startswith("harness-local/"):
            buckets["records"].append(f)
        else:
            buckets["code"].append(f)
    counts = {k: len(v) for k, v in buckets.items()}
    return {
        "total": sum(counts.values()),
        **counts,
        "code_files": sorted(buckets["code"]),
        "test_files": sorted(buckets["tests"]),
    }


def tracked_files() -> set[str]:
    return set(proc.run(["git", "ls-files"], cwd=ROOT).stdout.split())


def scan() -> tuple[list[Candidate], dict[str, set[str]]]:
    tracked = tracked_files()
    targets = makefile_targets()
    invoked = invoked_by_makefile(targets, tracked)
    owned = {m: tool for tool, t in PAGE_TOOLS.items() for m in t["owns"]}
    bases = ("scripts", "harness", "evidence")
    all_py = [
        p
        for base in bases
        for p in sorted((ROOT / base).rglob("*.py"))
        if str(p.relative_to(ROOT)) in tracked
        and "/tests/" not in str(p.relative_to(ROOT))
        and "conftest" not in p.name
        and "harness/bin/tdt_test_visibility/" not in str(p.relative_to(ROOT))
    ]
    edges = import_edges(all_py)
    importers: dict[str, set[str]] = {}
    for mod, deps in edges.items():
        for d in deps:
            importers.setdefault(d, set()).add(mod)
    found: list[Candidate] = []
    for path in all_py:
        rel = str(path.relative_to(ROOT))
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        fns = page_functions(tree)
        prints = sum(
            1
            for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        )
        found_by = ""
        if fns:
            found_by = "renderer"
        elif rel in invoked:
            found_by = "printer"
        if not found_by:
            continue
        text = path.read_text(encoding="utf-8")
        hits = {t for t, recipe in targets.items() if module_hits(rel, recipe)}
        imps = sorted(importers.get(rel, ()))
        for imp in imps:
            for t, recipe in targets.items():
                if module_hits(imp, recipe):
                    hits.add(t)
        found.append(
            Candidate(
                module=rel,
                found_by=found_by,
                functions=fns,
                prints=prints,
                targets=sorted(hits),
                importers=imps,
                ir=sorted(k for k, pat in IR.items() if re.search(pat, text)),
                lines=len(text.splitlines()),
                tool=owned.get(rel, ""),
            )
        )
    return found, edges


def main() -> int:
    found, _ = scan()
    tools = [c for c in found if c.tool]
    orphans = [c for c in found if not c.tool]
    for c in orphans:
        cls, why = CLASSES.get(c.module, ("UNCLASSIFIED", ""))
        c.cls, c.why = cls, why
    views = sum(1 for c in orphans if c.cls == "view")
    total = len(orphans)
    tool_caps = {
        "explain": {
            "code": r"scripts/explain\.py|from explain|import explain|explain_gates"
            r"|explain_targets|explain_brief",
            "docs": r"make explain|scripts/explain",
        },
        "selftest": {
            "code": r"harness\.core\.selftest|harness/core/selftest|selftest_page|make selftest",
            "docs": r"harness\.core\.selftest|harness/core/selftest",
        },
        "tip-audit": {
            "code": r"tip_audit|tip-audit|tip_inputs|tip_stamps",
            "docs": r"tip-audit|tip_audit",
        },
        "scorecard": {
            "code": r"harness/scorecard|harness\.scorecard|make scorecard",
            "docs": r"scorecard",
        },
    }
    consumer_counts = {tool: consumers(pat["code"]) for tool, pat in tool_caps.items()}
    tracked = tracked_files()
    in_universe = {c.module for c in found}
    owned_py = sorted(
        m for t in PAGE_TOOLS.values() for m in t["owns"] if m.endswith(".py") and m in tracked
    )
    absent_py = [m for m in owned_py if m not in in_universe]
    split = line_split()
    pages = measure_pages()
    doc = {
        "criterion": CRITERION,
        "population_rule": "tracked, non-test scripts/ | harness/ | evidence/ module that is a "
        "renderer by name or a module a Makefile recipe names (path or -m) with no renderer; the "
        "only carved-out path is harness/bin/tdt_test_visibility/ (a tooling package, not pages)",
        "page_tools": PAGE_TOOLS,
        "page_tools_owned": owned_py,
        "owned_not_in_universe": absent_py,
        "tool_modules": [asdict(c) for c in tools],
        "orphans": [asdict(c) for c in orphans],
        "consumers": consumer_counts,
        "line_split": {**split, "fold": fold_split(orphans, split)},
        "view_groups": view_groups(orphans),
        "wall_inputs": wall_input_counts(in_universe),
        "flags": {"json": flag_count("--json"), "brief": flag_count("--brief")},
        "byte_baselines": {**RECORDED_BASELINES, **pages["bytes"]},  # type: ignore[dict-item]
        "explain_catalogue": pages["explain_catalogue"],
        "counts": {
            "universe": len(found),
            "tool_modules": len(tools),
            "page_tools": len(PAGE_TOOLS),
            "orphans": total,
            "views": views,
            "one_off": sum(1 for c in orphans if c.cls == "one-off"),
            "different": sum(1 for c in orphans if c.cls == "different"),
            "unclassified": sum(1 for c in orphans if c.cls == "UNCLASSIFIED"),
            "view_share": round(views / total, 3) if total else 0.0,
            "found_by": {
                leg: sum(1 for c in orphans if c.found_by == leg) for leg in ("renderer", "printer")
            },
            "orphan_lines": sum(c.lines for c in orphans),
            "views_without_ir": sum(1 for c in orphans if c.cls == "view" and not c.ir),
        },
    }
    out = ROOT / "evidence" / "projection" / "census.json"
    out.write_text(json.dumps(doc, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(doc["counts"], indent=1))  # noqa: T201 - this script prints its summary
    for c in orphans:
        targets = ",".join(c.targets) or "-"
        print(  # noqa: T201
            f"{c.cls:10s} {c.module:40s} {c.lines:4d}L {c.found_by:8s} targets={targets}"
        )
    print(  # noqa: T201
        "UNCLASSIFIED:", [c.module for c in orphans if c.cls == "UNCLASSIFIED"]
    )
    for tool, cc in consumer_counts.items():
        print(  # noqa: T201
            f"{tool:10s} total={cc['total']} code={cc['code']} docs={cc['docs']} "
            f"tests={cc['tests']} records={cc['records']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
