"""`check_sizes.py --write`: record a split or a shrink, and refuse to raise a recorded budget.

Split out of `check_sizes.py`, which sat exactly at its recorded budget when the refusal guard
arrived: the rules stay in `check_sizes.py` (ceiling, exempt, `SMALL_FILE_LINES`, ROOT/BUDGETS)
and are read from it, never restated here.

A raise used to be a trusted convention. `landing-6` broke it (`pieces.py` 694 -> 701 written
into the budget, so growth read as named debt), and `--write` now refuses one mechanically: every
covered file with a recorded budget of at least `SMALL_FILE_LINES` is compared before anything is
written. A new file still gets its size; an equal or lower size is recorded as today; a recorded
budget under 50 lines is stale by rule, not a ceiling, so it is replaced rather than treated as a
ratchet. Both forms are covered: the whole tree, and the filtered form for only the chosen files.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import check_sizes  # pyrefly: ignore[missing-import] - a sibling script


def write_targets(raw_paths: list[str], files: list[tuple[str, int, int]]) -> list[str]:
    """The in-scope files named by `--write` arguments: an exact path or a directory prefix.

    A filter is what keeps one lane's re-record from writing down another lane's in-flight
    growth as tomorrow's baseline: the untouched budgets stay exactly as they were.
    """
    rels = [rel for rel, _size, _ceiling in files]
    chosen: list[str] = []
    for raw in raw_paths:
        wanted = Path(raw)
        if wanted.is_absolute():
            try:
                wanted = wanted.relative_to(check_sizes.ROOT)
            except ValueError:
                raise SystemExit(f"size: --write {raw}: no file in scope matches") from None
        prefix = wanted.as_posix().removeprefix("./").rstrip("/")
        matched = [rel for rel in rels if rel == prefix or rel.startswith(f"{prefix}/")]
        if not matched:
            raise SystemExit(f"size: --write {raw}: no file in scope matches")
        chosen.extend(matched)
    return sorted(set(chosen))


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


def record(raw_paths: list[str], files: list[tuple[str, int, int]], budgets: dict[str, int]) -> int:
    """Write the budget table for `--write`, after the raise refusal has passed."""
    sizes = {rel: size for rel, size, _ceiling in files}
    chosen = set(write_targets(raw_paths, files)) if raw_paths else set(sizes)
    refuse_raised_budgets(chosen, sizes, budgets)
    small = check_sizes.SMALL_FILE_LINES
    if raw_paths:
        budgets.update({rel: sizes[rel] for rel in chosen if sizes[rel] >= small})
        print(
            f"size: budgets recorded for {len(chosen)} file(s) "
            f"(filtered to {len(raw_paths)} path(s); other budgets untouched)"
        )
    else:
        budgets = {rel: size for rel, size, _ceiling in files if size >= small}
        print(f"size: budgets recorded for {len(budgets)} file(s)")
    check_sizes.BUDGETS.write_text(json.dumps(budgets, indent=2, sort_keys=True) + "\n")
    return 0
