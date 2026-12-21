"""The scorecard, bottleneck leaderboard and 10x ladder printed by `make eval`.

Rendering only: every number comes from the snapshot `eval_sources.py` built, so the table can be
re-graded from `--json` without re-measuring. Units come from each row's `unit` field (ms or B).
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import Any


def _unit_stat(row: Mapping[str, Any], name: str) -> str:
    unit = str(row.get("unit", "ms"))
    value = row.get(f"{name}_{unit}")
    if value is None:
        return "—"
    suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
    return f"{float(value):,.0f} {suffix}"


def _ratio(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}x"


def print_scorecard(doc: Mapping[str, Any]) -> None:
    bench = doc.get("bench") or {}
    print(
        f"eval: pool {str(doc.get('pool_sha') or '')[:16]} · profile {doc.get('profile')}"
        f" · workers {doc.get('workers')} · n={doc.get('n')} · label {bench.get('label')}"
    )
    header = (
        f"{'row':<24}{'kind':<9}{'n':>3}  {'p50 ms/B':>10}  {'p95 ms/B':>10}  {'share %':>7}"
        f"  {'baseline':>10}  {'target':>10}  {'xbase':>6}  {'x10x':>6}  status"
    )
    print(header)
    print("-" * len(header))
    for row in doc.get("rows", []):
        share = "—" if row.get("share_pct") is None else f"{row['share_pct']:.1f}"
        unit = str(row.get("unit", "ms"))
        target = row.get("target")
        suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
        target_text = "—" if target is None else f"{float(target):,.0f} {suffix}"
        baseline_key = f"baseline_{unit}"
        baseline = row.get(baseline_key)
        baseline_text = "—" if baseline is None else f"{float(baseline):,.0f} {suffix}"
        fixture = str(row.get("fixture") or "")
        fixture_text = f"  [measured on {fixture}]" if fixture else ""
        print(
            f"{row['label']:<24}{row['kind']:<9}{row['n']:>3}  {_unit_stat(row, 'p50'):>10}"
            f"  {_unit_stat(row, 'p95'):>10}  {share:>7}  {baseline_text:>10}"
            f"  {target_text:>10}"
            f"  {_ratio(row['x_baseline']):>6}  {_ratio(row['x_10x']):>6}"
            f"  {row['status']}{fixture_text}"
        )
    for row in doc.get("rows", []):
        if not row["measured"]:
            print(f"  NOT MEASURED {row['label']}: {row['why']}")


def print_leaderboard(doc: Mapping[str, Any]) -> None:
    measured = [row for row in doc.get("rows", []) if row["measured"]]

    def _p50(row: Mapping[str, Any]) -> float | None:
        return row.get(f"p50_{row.get('unit', 'ms')}")

    units: list[str] = []
    for row in measured:
        unit = str(row.get("unit", "ms"))
        if unit not in units:
            units.append(unit)
    print("\nbottleneck leaderboard (worst measured rows first, ranked per unit):")
    for unit in units:
        rows = [row for row in measured if str(row.get("unit", "ms")) == unit]
        rows.sort(key=lambda row: (_p50(row) is None, -(_p50(row) or 0.0)))
        print(f"  {unit}:")
        for rank, row in enumerate(rows[:12], start=1):
            parent = next((one for one in measured if one.get("id") == row.get("parent")), None)
            parent_stat = f" ({_unit_stat(parent, 'p50')})" if parent is not None else ""
            share = (
                f" · {row['share_pct']:.1f} % of parent{parent_stat}"
                if row.get("parent") and row.get("share_pct") is not None
                else ""
            )
            print(f"    {rank:>2}. {row['label']:<24} {_unit_stat(row, 'p50'):>10}{share}")


def _ladder_bar(
    baseline: float, current: float | None, unit: str = "ms", width: int = 36
) -> list[str]:
    """Two lines: the log-speedup ruler (1x 2x 5x 10x) and a tick where the reading sits."""
    two, five = round(width * math.log10(2)), round(width * math.log10(5))
    marks = {"1x": 0, "2x": two, "5x": five, "10x": width - 2}
    labels = [" "] * (width + 1)
    for text, col in marks.items():
        for offset, ch in enumerate(text):
            labels[col + offset] = ch
    bar = ["─"] * (width + 1)
    for col in (two, five, width):
        bar[col] = "┴"
    suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
    if current is None or baseline <= 0 or current <= 0:
        tick = "      (NOT MEASURED)"
    else:
        speedup = baseline / current
        col = min(width, max(0, round(width * math.log10(max(speedup, 1.0)) / math.log10(10))))
        tick = f"      ▲ now {current:,.0f} {suffix} = {speedup:.2f}x of baseline"
    return ["".join(labels), "".join(bar), tick]


def print_ladder(doc: Mapping[str, Any]) -> None:
    print("\n10x ladder (baseline → 2x → 5x → 10x; the tick is this reading):")
    for row in doc.get("rows", []):
        unit = str(row.get("unit", "ms"))
        base = row.get(f"baseline_{unit}")
        if row["kind"] != "journey" or not base:
            continue
        base = float(base)
        current = row.get(f"p50_{unit}")
        suffix = "ms" if unit == "ms" else ("B" if unit == "bytes" else unit)
        target = row.get("target")
        target_line = f" · target ≤ {float(target):,.0f} {suffix}" if target is not None else ""
        fixture = str(row.get("fixture") or "")
        fixture_line = f" · measured on {fixture}" if fixture else ""
        print(
            f"  {row['label']:<12} baseline {base:,.0f} {suffix} → 2x {base / 2:,.0f}"
            f" → 5x {base / 5:,.0f} → 10x {base / 10:,.0f} {suffix}{target_line}{fixture_line}"
        )
        for line in _ladder_bar(base, current, unit):
            print(f"  {'':<12} {line}")
