"""The page and the document: the table a person reads, the JSON a machine reads.

Nothing here computes a cell. It formats the seven adapter A answered, prints `nm` for the six it
could not, and names the adapters that answered in the header -- because a row that is silently
partial is the failure this whole shape exists to prevent. The absence word and its list live in
`harness/cost/git.py`, beside the measurement that decides what is missing.
"""

from __future__ import annotations

import json

from harness.cost.git import NM, RECORDER_CELLS, Row, Sheet

#: The answered columns, in reading order. `rework` is text and goes last so numbers stay aligned.
CELLS = ("commits", "files/commit", "churn", "reverts", "span", "landed")


def _answered(row: Row) -> tuple[str, ...]:
    return (
        str(row.commits),
        f"{row.median_files:g}/{row.max_files}",
        str(row.churn),
        str(row.reverts),
        f"{row.span_minutes}m",
        "yes" if row.landed else "no",
    )


def _rework(row: Row) -> str:
    return ", ".join(f"{path} ({count})" for path, count in row.rework) or "-"


def table(sheet: Sheet, elapsed: float = 0.0) -> str:
    """The header, one line per lane, and the key to `nm`."""
    header = ("lane", *CELLS, *RECORDER_CELLS, "rework")
    lines = [
        " | ".join(
            (
                "adapters: git",
                f"base: {sheet.base}",
                f"window: {sheet.window.isoformat() if sheet.window else 'any'}",
                f"{len(sheet.rows)} lane(s)",
            )
        ),
        "",
    ]
    body = [
        (row.lane, *_answered(row), *(NM for _ in RECORDER_CELLS), _rework(row))
        for row in sheet.rows
    ]
    widths = [max(len(cell) for cell in column) for column in zip(header, *body, strict=True)]
    for cells in (header, *body):
        lines.append(
            "  ".join(
                cell.ljust(width) if index in (0, len(header) - 1) else cell.rjust(width)
                for index, (cell, width) in enumerate(zip(cells, widths, strict=True))
            ).rstrip()
        )
    lines.append("")
    lines.append(
        f"{NM}: this adapter cannot measure it, never a zero | {len(sheet.rows)} lane(s) "
        f"| {elapsed:.1f} s"
    )
    return "\n".join(lines)


def document(sheet: Sheet) -> str:
    """The same sheet as JSON, with the absence stated per cell rather than implied by a null."""
    return json.dumps(
        {
            "adapters": ["git"],
            "base": sheet.base,
            "window": sheet.window.isoformat() if sheet.window else None,
            "rows": [_row(row) for row in sheet.rows],
        },
        indent=2,
    )


def _row(row: Row) -> dict[str, object]:
    return {
        "lane": row.lane,
        "commits": row.commits,
        "files_per_commit": {"median": _plain(row.median_files), "max": row.max_files},
        "churn": row.churn,
        "rework": [{"path": path, "commits": count} for path, count in row.rework],
        "reverts": row.reverts,
        "span_minutes": row.span_minutes,
        "landed": row.landed,
        **dict.fromkeys(RECORDER_CELLS, NM),
    }


def _plain(value: float) -> float:
    """`1.0` prints as `1` in JSON too: a median of one file is a count, not a float."""
    return int(value) if float(value).is_integer() else value
