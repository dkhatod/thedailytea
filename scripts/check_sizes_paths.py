"""Path and key plumbing for the size gate: list names, write targets, dead budget keys.

Split out of the three size-gate modules (each at its recorded budget); the rules stay there.
"""

from __future__ import annotations

import sys
from pathlib import Path

import check_sizes  # pyrefly: ignore[missing-import] - a sibling script

#: How many paths a summary line names before it counts the rest. Enough to recognize your own.
NAMED = 3


def names_of(paths: list[str], limit: int = NAMED) -> str:
    """A capped, sorted list of paths: a count alone never answers "is one of them mine?"."""
    ordered = sorted(paths)
    shown = ", ".join(ordered[:limit])
    return shown + (f" and {len(ordered) - limit} more" if len(ordered) > limit else "")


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


def refuse_dead_budget_keys(sizes: dict[str, int], budgets: dict[str, int]) -> None:
    """Refuse when a recorded budget key names no file in scope.

    A moved or renamed file would otherwise slip past the gate: `budgets.get(rel, ceiling)` gives
    the new path the 700-line ceiling and the old key lingers in the table unseen.
    """
    dead = sorted(rel for rel in budgets if rel not in sizes)
    if not dead:
        return
    for rel in dead:
        print(
            f"size: refused: {rel}: recorded budget {budgets[rel]} has no file",
            file=sys.stderr,
        )
    raise SystemExit(
        "size: a recorded budget key must name a file: update or remove the moved/renamed row "
        "instead of re-budgeting the new path to the ceiling"
    )
