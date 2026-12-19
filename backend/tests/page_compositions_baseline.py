"""Tracked writer for `page_compositions_baseline.json`, the page-composition oracle's pin.

`test_curated_page_compositions.py::test_only_the_composed_desk_s_pages_move` compares every
desk's pages (excluding the composed desks and the colophon) against this tracked baseline on the
two refetched nights. After inspecting the pages that moved, re-pin the baseline from this
worktree's engine:

    uv run python backend/tests/page_compositions_baseline.py --write

The baseline is tracked because a diff of it records a design decision (ADR-0121), not a cache.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.curated.contracts.page_plan import PagePlan
from app.curated.probes import review
from app.curated.probes.day_source import MEASURED as CORPUS
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

BASELINE = Path(__file__).resolve().parent / "page_compositions_baseline.json"

NIGHTS = ("day-2026-12-01-refetched", "day-2026-11-30-refetched")

COMPOSED_DESKS = ("anime", "youtube")

EXCLUDED_ROLES = ("colophon",)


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


def pinned_pages(plan: PagePlan) -> dict[str, list]:
    """The pages the oracle compares: every desk except the composed desks and the colophon."""
    included: dict[str, list] = {}
    for key, pages in keyed_pages(plan).items():
        desk = key.rsplit("#", 1)[0]
        if desk in COMPOSED_DESKS or desk in EXCLUDED_ROLES:
            continue
        included[key] = pages
    return included


def night_plan(name: str) -> PagePlan:
    review.MEASURED = CORPUS
    one = one_day_edition(name, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    plan = compose_plans(style=load_style(), editorial=one.plan, facts=facts, frames=("a4",))
    return plan.page_plans["a4"]


def write(names: tuple[str, ...] = NIGHTS) -> dict[str, dict[str, list]]:
    payload = {name: pinned_pages(night_plan(name)) for name in names}
    BASELINE.write_text(json.dumps(payload))
    return payload


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="re-pin the baseline from this tree")
    args = parser.parse_args(argv)
    if not args.write:
        parser.error("pass --write to re-pin the baseline")
    payload = write()
    for name, pages in payload.items():
        print(f"{name}: {len(pages)} pinned pages -> {BASELINE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
