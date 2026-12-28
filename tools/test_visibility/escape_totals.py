"""Sum scored selections into the escape report totals and denominator.

Split from impact_numbers so the graph numbers and the escape report stay within their budgets.
"""

from __future__ import annotations


def escape_totals(scores: list[dict]) -> dict:
    """Sum scored selections: joined/unproven rows count over-selection, judged rows count pairs."""
    totals: dict[str, int | float] = {
        "selections": len(scores),
        "joined": 0,
        "judged": 0,
        "unproven": 0,
        "pairs": 0,
        "escaped": 0,
        "excused": 0,
        "pre_existing": 0,
        "failures_total": 0,
        "selected_in_run": 0,
        "selected_passed": 0,
    }
    for scored in scores:
        if scored.get("truth_joined"):
            totals["joined"] += 1
            totals["selected_in_run"] += scored["selected_in_run"]
            totals["selected_passed"] += scored["selected_passed"]
        if not scored["judged"]:
            if scored.get("truth_joined"):
                totals["unproven"] += 1
            continue
        totals["judged"] += 1
        totals["pairs"] += scored["failures"]
        totals["escaped"] += scored["escaped"]
        totals["excused"] += scored["excused"]
        totals["pre_existing"] += scored["pre_existing"]
        totals["failures_total"] += scored["failures_total"]
    totals["rate"] = (totals["escaped"] / totals["pairs"]) if totals["pairs"] else 0.0
    return totals
