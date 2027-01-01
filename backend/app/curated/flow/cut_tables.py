"""The cuts a style draws, loaded from their committed tables.

Split from `book.py` so the composer keeps its budget; `book.cuts_for` re-exports it.
"""

from __future__ import annotations

from app.curated.contracts.style import Style
from app.curated.runtime import memo as memo_mod
from app.curated.typeset import Cut, MetricsError, load_cut


def cuts_for(style: Style) -> dict[str, Cut]:
    """Every cut the style draws, loaded once per request from its committed table (§2.6)."""
    memo = memo_mod.active()
    if memo is None:
        return _cuts(style)
    return dict(memo.reuse("cuts", style, lambda: _cuts(style)))


def _cuts(style: Style) -> dict[str, Cut]:
    return {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}


def cut_table_gaps(style: Style) -> list[tuple[str, str, str]]:
    """Every style face cut whose width table preview would fail to load."""
    gaps: list[tuple[str, str, str]] = []
    for cut, font in sorted(style.fonts.items()):
        metrics_id = font.metrics_id.strip()
        if not metrics_id:
            gaps.append(
                (
                    cut,
                    metrics_id,
                    f"font {cut!r} states no metrics_id, so preview cannot measure its lines",
                )
            )
            continue
        try:
            load_cut(metrics_id)
        except MetricsError as error:
            gaps.append(
                (
                    cut,
                    metrics_id,
                    f"font {cut!r} names metrics_id {metrics_id!r}, which has no usable "
                    f"width table: {error}",
                )
            )
    return gaps
