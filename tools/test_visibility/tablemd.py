"""Reading a rendered markdown page back: rows, and the verdict column.

Two readers, one walk. :func:`measured_rows` counts what a page actually
shows (so "nothing measured" can be said out loud) and :func:`has_breach`
finds a BREACH verdict cell (so `--strict` can gate on it). A second parser
would drift, and the row count and the verdict would then disagree about the
same page -- exactly the class of quiet lie this module exists to stop.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterator

__all__ = ["has_breach", "has_refusal", "measured_rows"]

#: The word a canned report prints in its `trusted` column when its own numbers cannot be trusted.
REFUSED = "REFUSED"


def _table_cells(markdown: str) -> Iterator[tuple[list[str], str]]:
    """``(cells, kind)`` for every table row; kind is header, separator or data.

    The first row after a non-table line is that table's header, so a data
    cell that merely says 'verdict' never moves the column. Escaped pipes
    (``\\|``, as ``_fmt_cell`` emits) do not split cells. One walk, two
    readers (:func:`has_breach`, :func:`measured_rows`): a second parser would
    drift and the verdict and the row count would disagree about the same page.
    """
    at_table_start = True
    for line in markdown.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            at_table_start = True
            continue
        # Leading pipe makes the first split piece empty; a trailing pipe
        # makes the last piece empty. Drop only those artifacts.
        cells = re.split(r"(?<!\\)\|", stripped)[1:]
        if stripped.endswith("|") and cells and cells[-1] == "":
            cells = cells[:-1]
        cells = [cell.strip() for cell in cells]
        if at_table_start:
            at_table_start = False
            yield cells, "header"
            continue
        if cells and all(cell and set(cell) <= {"-"} for cell in cells):
            yield cells, "separator"
            continue
        yield cells, "data"


def measured_rows(markdown: str) -> int:
    """Data rows a rendered page actually shows (0 = nothing matched).

    This is what `--strict` reads: with no measured row there is nothing to
    breach, so a strict run would be a guaranteed pass rather than a gate.
    """
    return sum(1 for _cells, kind in _table_cells(markdown) if kind == "data")


def has_refusal(markdown: str) -> bool:
    """True when a report refused itself: a `trusted` cell that starts with ``REFUSED``.

    The third shape a page can be, beside *breach* (a number over budget) and *nothing measured*
    (`--strict`): a number the report knows is wrong. Header-aware like :func:`has_breach`, so the
    word in prose or in another column is never read as a refusal, and one walk parses all three.
    A refusal never depends on `--strict`: strict is about having nothing to judge, and this is
    about having something that would be judged wrongly.
    """
    trusted_idx: int | None = None
    for cells, kind in _table_cells(markdown):
        if kind == "header":
            lowered = [cell.lower() for cell in cells]
            trusted_idx = lowered.index("trusted") if "trusted" in lowered else None
            continue
        if kind != "data" or trusted_idx is None or trusted_idx >= len(cells):
            continue
        if cells[trusted_idx].startswith(REFUSED):
            return True
    return False


def has_breach(markdown: str, metrics: Collection[str] | None = None) -> bool:
    """True when a rendered table row's verdict cell is exactly ``BREACH``.

    Header-aware: the verdict column index comes from the header row
    (case-insensitive), so prose (e.g. the error-budget takeaway line)
    and BREACH-looking text in other cells never count, and a table with
    no verdict column never breaches. Only error-budget emits BREACH
    verdicts today, so a strict check on other reports is a no-op.
    Escaped pipes (``\\|``, as ``_fmt_cell`` emits) do not split cells,
    and 'insufficient history' verdicts are not ``BREACH``.

    Scoped form: when ``metrics`` is given, only rows whose first cell
    (the metric column, as ``_error_budget_takeaway`` reads ``row[0]``)
    is exactly in ``metrics`` count; ``None`` is the unscoped any-BREACH
    check and an empty collection never breaches.
    """
    wanted: set[str] | None = None if metrics is None else set(metrics)
    verdict_idx: int | None = None
    for cells, kind in _table_cells(markdown):
        if kind == "header":
            lowered = [cell.lower() for cell in cells]
            verdict_idx = lowered.index("verdict") if "verdict" in lowered else None
            continue
        if kind == "separator" or verdict_idx is None or not cells:
            continue
        if (
            len(cells) > verdict_idx
            and cells[verdict_idx] == "BREACH"
            and (wanted is None or cells[0] in wanted)
        ):
            return True
    return False
