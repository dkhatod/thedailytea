"""The policy refusals and read-only checks for `check_sizes.py` and `size_pins.py`.

Split out of `check_sizes_write.py`, which sat exactly at its recorded budget (88/88) when the
second refusal arrived. The rules stay in `check_sizes.py` (`SMALL_FILE_LINES`, ROOT/BUDGETS) and
are read from it, never restated here.

1. **An unreasoned raise is refused.** A recorded budget of at least `SMALL_FILE_LINES` may not be
   exceeded by `--write`: `landing-6` wrote `pieces.py` 694 -> 701 into the table and growth read
   as named debt. A justified raise within the scope ceiling goes through
   `scripts/size_pins.py --write --why REASON`, which records the reason beside the budget.
2. **Above-ceiling debt needs a written reason.** A new file over its ceiling and any recorded row
   over its ceiling is named in `scripts/size_debt_reasons.json` (beside `size_budgets.json`, one
   `{path: reason}` row) before it is accepted; otherwise the gate and both writers refuse.
3. **A read-only run sees the same policy.** Every scoped file at or above `SMALL_FILE_LINES`
   carries a budget row, and no recorded row sits above its ceiling without a reason.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import check_sizes  # pyrefly: ignore[missing-import] - a sibling script

REASONS = "size_debt_reasons.json"


def reasons_path() -> Path:
    """Resolved from `BUDGETS`, so a test fixture pointing the table at a scratch tree works."""
    return check_sizes.BUDGETS.with_name(REASONS)


def debt_reasons() -> dict[str, str]:
    path = reasons_path()
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def has_reason(reasons: dict[str, str], rel: str) -> bool:
    reason = reasons.get(rel)
    return isinstance(reason, str) and bool(reason.strip())


def refuse_raised_budgets(
    chosen: set[str],
    sizes: dict[str, int],
    budgets: dict[str, int],
    *,
    why: str | None = None,
    ceilings: dict[str, int] | None = None,
) -> None:
    """Refuse a raise without a reason, or any raise above its scope ceiling.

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
    if why is None or not why.strip():
        for rel, recorded, size in raised:
            print(
                f"size: --write refused: {rel}: recorded budget {recorded}, now {size} lines",
                file=sys.stderr,
            )
        raise SystemExit(
            "size: --write records a split or a shrink, never growth: split the file by "
            "responsibility, then --write the original at its lower size and the new file at its "
            "own; a justified raise within the ceiling is scripts/size_pins.py --write --why "
            "'<reason>'"
        )
    above = [
        (rel, recorded, size, (ceilings or {}).get(rel, size))
        for rel, recorded, size in raised
        if ceilings is not None and rel in ceilings and size > ceilings[rel]
    ]
    if above:
        for rel, recorded, size, ceiling in above:
            print(
                f"size: --write refused: {rel}: {size} lines exceeds the {ceiling}-line ceiling "
                f"(was {recorded})",
                file=sys.stderr,
            )
        raise SystemExit(
            "size: --write will not raise a budget above its scope ceiling (700 Python, 1900 "
            "Svelte): split the file by responsibility"
        )


def refuse_unreasoned_new_debt(
    chosen: set[str],
    files: list[tuple[str, int, int]],
    budgets: dict[str, int],
    reasons: dict[str, str],
) -> None:
    """Refuse a file above its scope ceiling without a written reason."""
    small = check_sizes.SMALL_FILE_LINES
    unreasoned = [
        (rel, size, ceiling)
        for rel, size, ceiling in files
        if rel in chosen
        and (rel not in budgets or budgets[rel] < small)
        and size > ceiling
        and not has_reason(reasons, rel)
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


def refuse_unreasoned_over_ceiling(
    files: list[tuple[str, int, int]],
    budgets: dict[str, int],
    reasons: dict[str, str],
) -> None:
    """Refuse a recorded budget above its scope ceiling with no written reason."""
    unreasoned = [
        (rel, budgets[rel], ceiling)
        for rel, _size, ceiling in files
        if budgets.get(rel, -1) > ceiling and not has_reason(reasons, rel)
    ]
    if not unreasoned:
        return
    for rel, recorded, ceiling in unreasoned:
        print(
            f"size: --write refused: {rel}: recorded budget {recorded} is over ceiling {ceiling}, "
            "no written reason",
            file=sys.stderr,
        )
    raise SystemExit(
        f"size: --write will not keep an over-ceiling recorded row without a reason: name it in "
        f"scripts/{REASONS} (path -> reason) or split the file"
    )


def policy_problems(
    files: list[tuple[str, int, int]], budgets: dict[str, int]
) -> dict[str, list[str]]:
    """Read-only breaches: unrecorded >= 50 files and unreasoned over-ceiling rows."""
    small = check_sizes.SMALL_FILE_LINES
    reasons = debt_reasons()
    problems: dict[str, list[str]] = {}
    for rel, size, ceiling in files:
        if size < small:
            continue
        recorded = budgets.get(rel)
        issues: list[str] = []
        if recorded is None or recorded < small:
            issues.append("no recorded budget row")
        if recorded is not None and recorded > ceiling and not has_reason(reasons, rel):
            issues.append(f"over ceiling {ceiling} with no written reason")
        if issues:
            problems[rel] = issues
    return problems
