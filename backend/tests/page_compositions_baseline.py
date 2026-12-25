"""Tracked writer and read-only keyed diff for `page_compositions_baseline.json.gz`.

`test_curated_page_compositions.py::test_only_the_composed_desk_s_pages_move` compares every
desk's A4 pages (keyed by desk#ordinal, excluding the composed desks and the colophon) against this
tracked baseline on the two refetched nights. Inspect what moved without writing anything:

    uv run python backend/tests/page_compositions_baseline.py

The diff names every changed, added and removed page key and the first differing primitive path,
and lists the intentional exclusions. After inspecting the moved pages, one steward runs the full
regeneration from the integrated worktree:

    uv run python backend/tests/page_compositions_baseline.py --write

The baseline is tracked because a diff of it records a design decision (ADR-0121), not a cache.
Exit codes: 0 all pinned pages match, 1 a page moved, 2 the baseline is missing, malformed or
missing a night (never a pass).
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.curated.contracts.page_plan import PagePlan
from app.curated.probes import review
from app.curated.probes.day_source import MEASURED as CORPUS
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

BASELINE = Path(__file__).resolve().parent / "page_compositions_baseline.json.gz"

NIGHTS = ("day-2026-12-01-refetched", "day-2026-11-30-refetched")

COMPOSED_DESKS = ("anime", "youtube")

EXCLUDED_ROLES = ("colophon",)


class BaselineGap(Exception):
    """The diff or write had no comparable baseline: exit 2, never a pass."""


@dataclass(frozen=True)
class Move:
    """One pinned page that changed, was added or was removed, with its first moved path."""

    night: str
    key: str
    kind: str
    path: str = ""

    def __str__(self) -> str:
        where = f"{self.key}: {self.kind}"
        return f"{where} at {self.path}" if self.path else where


@dataclass(frozen=True)
class NightDiff:
    """One night's pinned comparison: how many pages were compared and which moved."""

    night: str
    compared: int
    moves: tuple[Move, ...] = ()
    excluded: tuple[str, ...] = ()


def keyed_pages(plan: PagePlan) -> dict[str, list]:
    """The plan's pages keyed by their desk and their ordinal within that desk.

    A page number is not a key. The oracle first keyed by page number, so a composed desk that
    gained one page moved every later page's number and reported forty pages "moved" for one
    desk's new page (7 December 2026). A desk prints several pages and prints them in order, so
    `news#2` is the second News page whatever sits above it.
    """
    out: dict[str, list] = {}
    seen: dict[str, int] = {}
    for page in plan.pages:
        key = page.desk or str(page.role)
        seen[key] = seen.get(key, 0) + 1
        out[f"{key}#{seen[key]}"] = [one.model_dump(mode="json") for one in page.primitives]
    return out


def _pinned(key: str) -> bool:
    desk = key.rsplit("#", 1)[0]
    return desk not in COMPOSED_DESKS and desk not in EXCLUDED_ROLES


def pinned_keys(keyed: Mapping[str, Any]) -> tuple[str, ...]:
    """The keys the oracle compares, in page order."""
    return tuple(key for key in keyed if _pinned(key))


def excluded_keys(keyed: Mapping[str, Any]) -> tuple[str, ...]:
    """The keys excluded on purpose: the composed desks and the excluded roles."""
    return tuple(key for key in keyed if not _pinned(key))


def pinned_pages(plan: PagePlan) -> dict[str, list]:
    """The pages the oracle compares: every desk except the composed desks and the colophon."""
    keyed = keyed_pages(plan)
    return {key: keyed[key] for key in pinned_keys(keyed)}


def first_path(old: Any, new: Any, at: str = "") -> str:
    """The first path where two JSON values differ, for a reviewable keyed diff."""
    if old == new:
        return at
    if isinstance(old, Mapping) and isinstance(new, Mapping):
        for key in sorted(set(old) | set(new)):
            child = f"{at}.{key}" if at else str(key)
            if key not in old or key not in new or old[key] != new[key]:
                return (
                    child
                    if key not in old or key not in new
                    else first_path(old[key], new[key], child)
                )
    if (
        isinstance(old, Sequence)
        and isinstance(new, Sequence)
        and not isinstance(old, (str, bytes))
        and not isinstance(new, (str, bytes))
    ):
        for index in range(max(len(old), len(new))):
            child = f"{at}[{index}]"
            if index >= len(old) or index >= len(new):
                return child
            if old[index] != new[index]:
                return first_path(old[index], new[index], child)
    return at or "value"


def diff_keyed(night: str, want: Mapping[str, Any], got: Mapping[str, Any]) -> tuple[Move, ...]:
    """Every key that moved, was added or was removed between two keyed page maps."""
    moves: list[Move] = []
    for key, value in got.items():
        if key not in want:
            moves.append(Move(night, key, "added"))
        elif value != want[key]:
            moves.append(Move(night, key, "changed", first_path(want[key], value, "primitives")))
    for key in want:
        if key not in got:
            moves.append(Move(night, key, "removed"))
    return tuple(moves)


def describe(diffs: Sequence[NightDiff]) -> str:
    """The read-only diff as reviewable lines: counts, exclusions, and every move with its path."""
    lines: list[str] = []
    for diff in diffs:
        excluded = ", ".join(diff.excluded) or "none"
        moved = len(diff.moves)
        lines.append(
            f"{diff.night}: {moved} of {diff.compared} pinned pages moved "
            f"(a4; excluded: {excluded})"
            if moved
            else f"{diff.night}: {diff.compared} of {diff.compared} pinned pages match "
            f"(a4; excluded: {excluded})"
        )
        lines.extend(f"  {one}" for one in diff.moves)
    return "\n".join(lines)


def night_plan(name: str) -> PagePlan:
    review.MEASURED = CORPUS
    one = one_day_edition(name, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    plan = compose_plans(style=load_style(), editorial=one.plan, facts=facts, frames=("a4",))
    return plan.page_plans["a4"]


def _read_text(path: Path) -> str:
    if path.suffix == ".gz":
        return gzip.decompress(path.read_bytes()).decode()
    return path.read_text()


def _write_text(path: Path, text: str) -> None:
    if path.suffix == ".gz":
        path.write_bytes(gzip.compress(text.encode(), compresslevel=9, mtime=0))
    else:
        path.write_text(text)


def _read_baseline(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise BaselineGap(
            f"no baseline at {path} — write one with:\n"
            f"  uv run python backend/tests/page_compositions_baseline.py --write"
        )
    try:
        document = json.loads(_read_text(path))
    except ValueError as bad:
        raise BaselineGap(f"{path} is not JSON ({bad}) — rewrite it with --write") from bad
    if not isinstance(document, dict):
        raise BaselineGap(f"{path} is not a JSON object — rewrite it with --write")
    return document


def load_baseline(path: Path = BASELINE) -> dict[str, Any]:
    return _read_baseline(path)


def _read_for_write(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        document = json.loads(_read_text(path))
    except ValueError as bad:
        raise BaselineGap(
            f"{path} is not JSON ({bad}); refusing to overwrite it — inspect or remove it, "
            f"then rewrite it with --write"
        ) from bad
    if not isinstance(document, dict):
        raise BaselineGap(
            f"{path} is not a JSON object; refusing to overwrite it — inspect or remove it, "
            f"then rewrite it with --write"
        )
    return document


def compare(baseline: Path = BASELINE) -> tuple[NightDiff, ...]:
    """Compose the two A4 nights and diff their pinned pages against the tracked baseline."""
    document = _read_baseline(baseline)
    missing = [name for name in NIGHTS if name not in document]
    if missing:
        raise BaselineGap(
            f"{baseline} has no night {missing[0]!r} (missing: {', '.join(missing)}) — "
            f"write one with: uv run python backend/tests/page_compositions_baseline.py --write"
        )
    for name in NIGHTS:
        if not isinstance(document[name], dict):
            raise BaselineGap(f"{baseline} night {name!r} is not an object of pages")
    diffs: list[NightDiff] = []
    for name in NIGHTS:
        want = document[name]
        keyed = keyed_pages(night_plan(name))
        got = {key: keyed[key] for key in pinned_keys(keyed)}
        diffs.append(
            NightDiff(
                night=name,
                compared=len(got),
                moves=diff_keyed(name, want, got),
                excluded=excluded_keys(keyed),
            )
        )
    return tuple(diffs)


def write(
    names: tuple[str, ...] = NIGHTS, *, baseline: Path = BASELINE
) -> dict[str, dict[str, list]]:
    """Re-pin the named nights and preserve every other night already in the baseline."""
    existing = _read_for_write(baseline)
    computed = {name: pinned_pages(night_plan(name)) for name in names}
    baseline.parent.mkdir(parents=True, exist_ok=True)
    _write_text(baseline, json.dumps({**existing, **computed}))
    return computed


def _say(diffs: Sequence[NightDiff]) -> int:
    moved = sum(len(one.moves) for one in diffs)
    print(describe(diffs), file=sys.stderr if moved else sys.stdout)
    if moved:
        print(
            "  inspect every move; re-pin only by the one steward's full --write after integration",
            file=sys.stderr,
        )
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="re-pin the baseline from this tree")
    parser.add_argument("--baseline", type=Path, default=BASELINE, help="the baseline file")
    args = parser.parse_args(argv)
    try:
        if args.write:
            payload = write(baseline=args.baseline)
            for name, pages in payload.items():
                print(f"{name}: {len(pages)} pinned pages -> {args.baseline}")
            return 0
        return _say(compare(args.baseline))
    except BaselineGap as gap:
        print(f"page compositions baseline: {gap}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
