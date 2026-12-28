"""One landing line for scripts/escape_rate.py: joined, unproven or judged."""

from __future__ import annotations

from typing import Any


def landing_line(scored: dict[str, Any]) -> str:
    head = f" at {str(scored.get('head_sha') or '?')[:12]}" if scored.get("head_sha") else ""
    prefix = f"landing pr={scored['pr']} run={scored['run_id']} policy={scored['policy']}"
    labels = (
        f" [mode={scored['mode']} contradicts universe]"
        if not scored.get("mode_consistent", True)
        else ""
    )
    if not scored.get("truth_joined"):
        return (
            f"{prefix} NOT MEASURED{head}: no clean full `land-suite` truth run"
            " (`git_snapshots.sha == head_sha`, dirty=false)"
        )
    if not scored["judged"]:
        return (
            f"{prefix} NOT PROVEN{head}: truth run has failures_total=0"
            " (recall needs a failing case)"
            f" over-selection {scored['selected_passed']}/{scored['selected_in_run']}{labels}"
        )
    return (
        f"{prefix} pairs={scored['failures']} escaped={scored['escaped']}"
        f" failures_total={scored['failures_total']}"
        f" excused={scored['excused']} pre-existing={scored['pre_existing']}"
        f" over-selection {scored['selected_passed']}/{scored['selected_in_run']}"
        f" universe={scored['universe_size']} fraction={scored['selected_fraction']:.4f}"
        f" ({scored['truth_runs']} truth run(s){head}){labels}"
    )
