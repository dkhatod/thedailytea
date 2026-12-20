"""Write or check the desk-page composition baseline for the two measured nights.

uv run python scripts/page_compositions_baseline.py --check
uv run python scripts/page_compositions_baseline.py --write
"""

from __future__ import annotations

import argparse
import copy
import json
from functools import cache
from pathlib import Path

from app.curated.contracts.page_plan import PagePlan
from app.curated.probes import review
from app.curated.probes.day_source import MEASURED as CORPUS
from app.curated.probes.review import one_day_edition
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "backend" / "tests" / "page_compositions_baseline.json"
NIGHTS = ("day-2026-12-01-refetched", "day-2026-11-30-refetched")


@cache
def night_snapshot(name: str) -> PagePlan:
    """One night's a4 page plan, composed once through the product composer."""
    review.MEASURED = CORPUS
    one = one_day_edition(name, directory=CORPUS, desks=True)
    facts = {item.item_id: item for item in one.pool}
    return compose_plans(
        style=load_style(), editorial=one.plan, facts=facts, frames=("a4",)
    ).page_plans["a4"]


def keyed_pages(plan: PagePlan) -> dict[str, list]:
    """The plan's pages keyed by their desk and their ordinal within that desk."""
    out: dict[str, list] = {}
    seen: dict[str, int] = {}
    for page in plan.pages:
        key = page.desk or str(page.role)
        seen[key] = seen.get(key, 0) + 1
        out[f"{key}#{seen[key]}"] = [one.model_dump(mode="json") for one in page.primitives]
    return out


def snapshot() -> dict[str, dict[str, list]]:
    """Every measured night present on disk, keyed and copied for an oracle."""
    return {
        name: keyed_pages(copy.deepcopy(night_snapshot(name)))
        for name in NIGHTS
        if (CORPUS / f"{name}.json").is_file()
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="store the baseline")
    parser.add_argument("--check", action="store_true", help="compare against the baseline")
    args = parser.parse_args(argv)
    measured = snapshot()
    if not measured:
        raise SystemExit("no measured corpus nights are present")
    if args.write:
        MANIFEST.write_text(json.dumps(measured, sort_keys=True) + "\n")
        print(f"page compositions: wrote {len(measured)} nights to {MANIFEST}")
        return 0
    if not MANIFEST.is_file():
        raise SystemExit(f"no baseline at {MANIFEST}; run --write")
    frozen = json.loads(MANIFEST.read_text())
    moved = [
        f"{name} {key}"
        for name, pages in measured.items()
        for key, page in pages.items()
        if frozen.get(name, {}).get(key) != page
    ]
    if moved:
        print(f"page compositions: {len(moved)} page(s) moved")
        for one in moved:
            print(f"  {one}")
        return 1
    print(f"page compositions: {len(measured)} nights match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
