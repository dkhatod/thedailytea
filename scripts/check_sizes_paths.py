"""Path and key plumbing for the size gate; the rules stay in the three size-gate modules."""

from __future__ import annotations

import os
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


def scoped_paths(root: Path | None = None) -> list[tuple[str, int]]:
    """(relative path, ceiling) for every in-scope file under `root`, reading no file.

    A changed-files run needs every in-scope path (dead budget keys, unscoped files) and the
    touched files' sizes — never every file's. Reading the whole tree to filter it was the cost.
    """
    scan_root = check_sizes.ROOT if root is None else root
    found: list[tuple[str, int]] = []
    seen: set[str] = set()
    for root_name, suffix, ceiling in check_sizes.SCOPES:
        base = scan_root / root_name
        if not base.exists():
            continue
        for path in base.rglob(f"*{suffix}"):
            rel = str(path.relative_to(scan_root))
            if check_sizes.exempt(rel) or not path.is_file() or rel in seen:
                continue
            seen.add(rel)
            found.append((rel, ceiling))
    return sorted(found)


def refuse_dead_budget_keys(sizes: dict[str, int], budgets: dict[str, int], quiet=False) -> None:
    """Refuse a budget key naming no file; source mode defers the integration-owned refresh.

    A renamed file would slip past: `budgets.get(rel, ceiling)` gives it the ceiling and the old
    key lingers unseen; non-quiet source names deferred rows."""
    dead = sorted(rel for rel in budgets if rel not in sizes)
    if os.environ.get("DERIVED_GATE_MODE") == "source":
        if dead and not quiet:
            print(f"size: deferred to integration: {', '.join(dead)}", file=sys.stderr)
        return
    if dead:
        for rel in dead:
            print(
                f"size: refused: {rel}: recorded budget {budgets[rel]} has no file",
                file=sys.stderr,
            )
        raise SystemExit(
            "size: a recorded budget key must name a file: update or remove the moved/renamed row "
            "instead of re-budgeting the new path to the ceiling"
        )
