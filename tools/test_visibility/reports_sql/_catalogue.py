"""The renderer's per-report data: default depth and absence line, keyed by report name.

Split from `_shared.py` so each module owns one thing: `_shared.py` is the SQL doctrine the
specs interpolate, and this is the two facts a report owns that its SQL cannot say.

An absence line is one short line, because it renders under "0 rows matched" and a reader
stops reading there — "nothing was measured" must never read as a clean result. A report
whose question is about a window of the record states why the window is empty here; a
report whose data is missing names the command that would collect it.
`reports.py` and `mttc.py` read both dicts from here; `reports.EMPTY_NOTES` /
`reports.DEFAULT_LIMITS` are the same two objects, not copies.
"""

from __future__ import annotations

__all__ = ["DEFAULT_LIMITS", "EMPTY_NOTES"]

#: Rows a report shows when the caller names no limit (``reports.DEFAULT_LIMIT``
#: for the rest): a prune queue and a slow-test list want different depths.
DEFAULT_LIMITS: dict[str, int] = {
    "slow": 50,
    "file-budget": 20,
    "hermeticity": 50,
    "desk-debt": 200,
}

#: What 0 matching rows mean, in the report's own words. Rendered only then, so
#: "nothing was measured" can never be mistaken for a clean result.
EMPTY_NOTES: dict[str, str] = {
    "cache-hit": "No cache-stage spans yet: telemetry absent, not a zero hit rate.",
    "order-dependent": "No candidates: the lake holds no alone/single-stage run to compare.",
    "compose-stages": "No job spans in the lake: the worker never ran with telemetry on "
    "(TDT_LOCAL_TELEMETRY) — nothing measured, not a fast issue.",
    "compose-families": "No compose family spans in the lake: the worker never ran a compose "
    "with telemetry on (TDT_LOCAL_TELEMETRY) — nothing measured, not a slow issue.",
    "error-budget": "No complete run in the lake yet, so there is no window to budget — not a "
    "clean suite.",
    "desk-debt": "No complete run in the lake yet, so no desk has debt to show — not a clean "
    "suite.",
    "release-ledger": "No run carries a git snapshot, so nothing is attributable to a commit: "
    "blank is not measured, never a healthy suite.",
    "defect-density": "No failure in the window: empty means nothing was measured as failing, "
    "not a healthy product.",
    "risk-heatmap": "No churn or coverage rows yet: run observe ingest after a pytest coverage "
    "run — nothing measured, not zero risk.",
    "route-risk": "No product spans in the lake: the API never ran with telemetry on "
    "(TDT_TELEMETRY_DIR) — nothing measured, not a safe product.",
    "blind-spots": "Every route-owning module has a covering test — or no coverage was "
    "collected, which is 'not collected', not 'untested'.",
    "product-latency": "No product spans in the lake: the API never ran with telemetry on "
    "(TDT_TELEMETRY_DIR) — not measured, not fast.",
    "n-plus-one": "No product spans in the lake: the API never ran with telemetry on "
    "(TDT_TELEMETRY_DIR) — not measured, not fast.",
    "surface-usage": "No surface to rank: the registry is empty and nothing has been recorded "
    "yet, so this says nothing about what is used.",
    "mttc": "No red episode yet: nothing in the lake has failed, or no file was executed in two "
    "runs — 0 rows is nothing measured, not a zero time to cause.",
    "suite-wall": "No test-bearing run carries both started_at and finished_at yet — nothing "
    "measured, not a fast suite.",
    "selection-cost": "No verify-changed selection recorded yet — a row whose run is a receipt "
    "or a sel-… id is shown as not measured, never a zero cost.",
}
