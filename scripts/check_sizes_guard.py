"""The two refusals `check_sizes.py --write` makes before it records anything.

Split out of `check_sizes_write.py`, which sat exactly at its recorded budget (88/88) when the
second refusal arrived. The rules stay in `check_sizes.py` (`SMALL_FILE_LINES`, ROOT/BUDGETS) and
are read from it, never restated here.

1. **A raise is refused.** A recorded budget of at least `SMALL_FILE_LINES` may not be exceeded:
   `landing-6` wrote `pieces.py` 694 -> 701 into the table and growth read as named debt.
2. **A new file over its ceiling is debt only with a written reason.** The `evidence` scope + the
   named-debt rule let `--write` record a brand-new 929-line file at its own size in silence, so
   a red gate became green. Now `scripts/size_debt_reasons.json` (beside `size_budgets.json`, one
   `{path: reason}` row) must name the debt first; without a reason `--write` refuses and writes
   nothing. Existing rows stay — `evidence/projection/census.py` 929 keeps its written reason.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import check_sizes  # pyrefly: ignore[missing-import] - a sibling script

#: Written reasons for named debt, beside `size_budgets.json` (`{path: reason}`).
REASONS = "size_debt_reasons.json"


def reasons_path() -> Path:
    """Resolved from `BUDGETS`, so a test fixture pointing the table at a scratch tree works."""
    return check_sizes.BUDGETS.with_name(REASONS)


def debt_reasons() -> dict[str, str]:
    path = reasons_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def refuse_raised_budgets(chosen: set[str], sizes: dict[str, int], budgets: dict[str, int]) -> None:
    """Refuse before writing anything if a covered file would raise its recorded budget.

    Only covered files are checked, so a filtered write never refuses over another lane's
    in-flight growth.
    """
    small = check_sizes.SMALL_FILE_LINES
    raised = [
        (rel, budgets[rel], sizes[rel])
        for rel in sorted(chosen)
        if sizes[rel] >= small and budgets.get(rel, -1) >= small and sizes[rel] > budgets[rel]
    ]
    if not raised:
        return
    for rel, recorded, size in raised:
        print(
            f"size: --write refused: {rel}: recorded budget {recorded}, now {size} lines",
            file=sys.stderr,
        )
    raise SystemExit(
        "size: --write records a split or a shrink, never growth: split the file, then --write "
        "the original at its lower size and the new file at its own"
    )


def refuse_unreasoned_new_debt(
    chosen: set[str],
    files: list[tuple[str, int, int]],
    budgets: dict[str, int],
    reasons: dict[str, str],
) -> None:
    """Refuse a NEW file above its scope ceiling unless its debt has a written reason."""
    unreasoned = [
        (rel, size, ceiling)
        for rel, size, ceiling in files
        if rel in chosen
        and rel not in budgets
        and size > ceiling
        and not reasons.get(rel, "").strip()
    ]
    if not unreasoned:
        return
    for rel, size, ceiling in unreasoned:
        print(
            f"size: --write refused: {rel}: {size} lines, over ceiling {ceiling}, no reason named",
            file=sys.stderr,
        )
    raise SystemExit(
        f"size: --write will not record a new file over its ceiling as named debt without a "
        f"reason: name it in scripts/{REASONS} (path -> reason) or split the file"
    )
