"""The view-classified page-orphans: whole-store projections printed by bare `make <x>`.

Split out of `census_classes.py` when the perf-loop scorecard and gate added page-orphans and the
table's recorded budget could not grow; the class table is data, so the view rows get their own
file and `census_classes.py` splices them back into one `CLASSES` dict.
"""

from __future__ import annotations

VIEW_CLASSES: dict[str, tuple[str, str]] = {
    # --- view: whole-store projection, bare `make <x>` --------------------------------------
    "scripts/adoption.py": ("view", "receipts lake -> per-session adoption rate"),
    "scripts/concepts.py": ("view", "scripts/concepts.json ledger -> one row per concept"),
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
    "scripts/worktree_prune.py": (
        "view",
        "git worktree list + refs -> one row per worktree and its prune decision",
    ),
    "scripts/view.py": (
        "view",
        "the one read verb: views as data (explain/Makefile -> census, claims.jsonl -> claims, "
        "tip_stamps/parameter_proofs/selftest -> walls, reds/reviews -> failures)",
    ),
}
