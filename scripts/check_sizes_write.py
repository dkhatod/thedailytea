"""`check_sizes.py --write`: record a split or a shrink, and refuse to raise a recorded budget.

Split out of `check_sizes.py`, which sat exactly at its recorded budget when the refusal guard
arrived: the rules stay in `check_sizes.py` (ceiling, exempt, `SMALL_FILE_LINES`, ROOT/BUDGETS)
and are read from it, never restated here.

Both refusals live in `check_sizes_guard.py` (a raise of a recorded budget; a new file over its
ceiling with no written reason in `scripts/size_debt_reasons.json`). A new file under its
ceiling still gets its size; an equal or lower size is recorded as today; a recorded budget under
50 lines is stale by rule, not a ceiling, so it is replaced rather than treated as a ratchet. Both
forms are covered: the whole tree, and the filtered form for only the chosen files.

A written budget equals the file's size, so 100 % of budget is the normal state of every
recorded file, never a lane's leftover headroom.
"""

from __future__ import annotations

import json
from pathlib import Path

import check_sizes  # pyrefly: ignore[missing-import] - a sibling script
import check_sizes_guard  # pyrefly: ignore[missing-import] - a sibling script
import check_sizes_paths  # pyrefly: ignore[missing-import] - a sibling script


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


def record(raw_paths: list[str], files: list[tuple[str, int, int]], budgets: dict[str, int]) -> int:
    """Write the budget table for `--write`, after the policy refusals have passed."""
    sizes = {rel: size for rel, size, _ceiling in files}
    reasons = check_sizes_guard.debt_reasons()
    check_sizes_paths.refuse_dead_budget_keys(sizes, budgets)
    chosen = set(write_targets(raw_paths, files)) if raw_paths else set(sizes)
    check_sizes_guard.refuse_raised_budgets(chosen, sizes, budgets)
    check_sizes_guard.refuse_unreasoned_new_debt(chosen, files, budgets, reasons)
    small = check_sizes.SMALL_FILE_LINES
    if raw_paths:
        prospective = {**budgets, **{rel: sizes[rel] for rel in chosen if sizes[rel] >= small}}
    else:
        prospective = {rel: size for rel, size, _ceiling in files if size >= small}
    check_sizes_guard.refuse_unreasoned_over_ceiling(files, prospective, reasons)
    if raw_paths:
        budgets.update({rel: sizes[rel] for rel in chosen if sizes[rel] >= small})
        print(
            f"size: budgets recorded for {len(chosen)} file(s) "
            f"(filtered to {len(raw_paths)} path(s); other budgets untouched)"
        )
    else:
        budgets = prospective
        print(f"size: budgets recorded for {len(budgets)} file(s)")
    check_sizes.BUDGETS.write_text(json.dumps(budgets, indent=2, sort_keys=True) + "\n")
    return 0
