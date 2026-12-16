"""What 0 matching rows mean, in each report's own words.

Split out of `_shared.py` so every new report's absence line is one row here,
beside the report's name, and the share-theory fragments keep their budget.
Rendered only when a report returns 0 rows, so "nothing was measured" can never
be mistaken for a clean result; an empty note is one short line.
"""

from __future__ import annotations

#: Report name -> the absence line rendered under "0 rows matched".
EMPTY_NOTES: dict[str, str] = {
    "cache-hit": "No cache-stage spans yet: telemetry absent, not a zero hit rate.",
    "order-dependent": "No candidates: the lake holds no alone/single-stage run to compare.",
    "compose-stages": "No job spans in the lake: the worker never ran with telemetry on "
    "(TDT_TELEMETRY) — nothing measured, not a fast issue.",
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
}
