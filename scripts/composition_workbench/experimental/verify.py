"""What a plan must prove before anyone judges it.

The checks read the plan and the source material, not the drawing. They answer
questions the drawing cannot: is every source block printed, once, in order? Do
two regions overlap? Does a part stop on a subheading? Does a continuation
resume where the last one stopped?
"""

from __future__ import annotations

from itertools import pairwise
from typing import Any

from ..model import Scenario
from .measure import Measure
from .plan import EditionPlan, Region

HEADING = "heading"
CHECKED_ROLES = {"lead", "story", "continuation", "brief"}


def _overlaps(regions: tuple[Region, ...]) -> list[str]:
    problems: list[str] = []
    for index, first in enumerate(regions):
        for second in regions[index + 1 :]:
            rows = first.row < second.bottom and second.row < first.bottom
            cols = first.col < second.right and second.col < first.right
            if rows and cols:
                problems.append(
                    f"{first.slot} ({first.part.item_id}) overlaps "
                    f"{second.slot} ({second.part.item_id})"
                )
    return problems


ORPHAN_ROWS = 4
"""Rows a titled region needs before a reader can start it: title, rule, and two
lines of copy. Fewer than this and the page has a headline at its foot with the
story overleaf, which reads as a page that ran out."""


def _orphans(m: Measure, plan: EditionPlan) -> list[str]:
    """A **story** headline too close to its copy is an orphaned headline.

    This is about the story shape only: a story's headline is furniture printed
    above the copy, so a two-row story region shows a headline and nothing to read.
    A brief is a different shape (a 17px headline and its copy in a small box), and
    a brief with no reading is reported by `_brief_problems`, not here. The two
    claims stay separate so a failure says which one broke.
    """
    problems: list[str] = []
    for page in plan.pages:
        for region in page.regions:
            if region.layout == "brief" or region.role == "brief":
                continue
            if region.role not in {"story", "lead"} or region.rows > ORPHAN_ROWS:
                continue
            problems.append(
                f"page {page.number}: {region.slot} gives {region.rows} rows to the "
                f"titled story {region.part.item_id}: an orphaned story headline"
            )
    return problems


def _brief_problems(m: Measure, plan: EditionPlan) -> list[str]:
    """A brief must print a headline *and* something to read, and print it whole.

    Two separate claims, and both belong to the brief shape:
    completeness (this part's nodes fit this box, by the model's own arithmetic) and
    reading (at least one text, list *or picture* node under the headline — a
    picture-first brief is a newspaper brief, not an empty one). Both are predicted
    from the model; neither is proof the browser drew it.
    """
    from . import spec

    problems: list[str] = []
    for page in plan.pages:
        for region in page.regions:
            if region.layout != "brief" and region.role != "brief":
                continue
            item = m.scenario.item(region.part.item_id)
            nodes = spec.brief_nodes(item, region.part.start, region.part.end)
            # A picture is reading material too: a brief of a headline and a
            # picture strip is a newspaper brief, and calling it empty would push
            # every picture-first entry onto a full story page for no reason.
            reading = [
                node
                for node in nodes
                if node.kind in {"text", "list", "picture"}
                and (node.text.strip() or node.items or node.url)
            ]
            if not reading:
                problems.append(
                    f"page {page.number}: brief {item.id} prints a headline with no "
                    f"reading in {region.rows} rows"
                )
            # Completeness is per part, not per item: a brief may print part of a
            # story, and the claim is that *this part's* nodes fit *this box*.
            needed = m.brief_height(
                item, region.span, region.part.start, region.part.end
            )
            if needed > region.rows:
                problems.append(
                    f"page {page.number}: brief {item.id} needs {needed} rows and "
                    f"has {region.rows}: it would clip"
                )
    return problems


def _empty_ranges(plan: EditionPlan) -> list[str]:
    """A region whose block range is empty: `end` is before `start`.

    This reads the plan's range, not the rendered page. It catches an invalid range
    — a region that claims a part and can print nothing from it — and says nothing
    about whether a renderer drew what the range names. Renamed from `_empty_regions`
    because "empty region" sounded like a rendered fact.
    """
    problems: list[str] = []
    for page in plan.pages:
        for region in page.regions:
            if region.part.end < region.part.start:
                problems.append(
                    f"page {page.number}: {region.slot} prints no block of "
                    f"{region.part.item_id}"
                )
    return problems


def check(scenario: Scenario, plan: EditionPlan) -> list[str]:
    """Every reason this *plan* may not print. Empty means the plan passed.

    These are plan-level claims: they compare the plan with the model. They are not
    proof that the browser drew what the plan says — that is
    `tests/test_rendered_content.py` (the page as text) and the browser probe
    (`experimental/probe.py`, per-region rows and clipping). A plan that agrees with
    itself is exactly the failure this repository has already had once.
    """
    m = Measure(scenario)
    scenario = m.scenario
    problems: list[str] = []
    printed: dict[str, int] = {}
    closed: dict[str, int] = {}

    for page in plan.pages:
        capacity = m.capacity_for(page.number)
        problems.extend(f"page {page.number}: {issue}" for issue in _overlaps(page.regions))
        for region in page.regions:
            if region.row < m.top_rows(page.number):
                problems.append(f"page {page.number}: {region.slot} prints over the masthead")
            if region.bottom > capacity:
                problems.append(
                    f"page {page.number}: {region.slot} reaches row {region.bottom} of {capacity}"
                )
            item = scenario.item(region.part.item_id)
            if region.part.end >= len(item.body) or region.part.start < 0:
                problems.append(
                    f"page {page.number}: {region.slot} prints a block that does not exist"
                )
                continue
            if item.body[region.part.end].get("kind") == HEADING:
                problems.append(
                    f"page {page.number}: {region.slot} stops on the subheading "
                    f"{item.body[region.part.end].get('text', '')!r}"
                )
            if region.role == "plate":
                # A plate prints the story's own cover block, then the text
                # resumes after it. It is still the story's first block.
                expected = closed.get(item.id, 0)
                if region.part.start != expected:
                    problems.append(
                        f"page {page.number}: plate {item.id} starts at "
                        f"{region.part.start}, but {expected} was the next block"
                    )
                closed[item.id] = region.part.end + 1
            elif region.role in CHECKED_ROLES and region.role != "brief":
                expected = closed.get(item.id, 0)
                if region.part.start != expected:
                    problems.append(
                        f"page {page.number}: {item.id} resumes at {region.part.start}, "
                        f"but {expected} was the next block"
                    )
                closed[item.id] = region.part.end + 1
            for index in range(region.part.start, region.part.end + 1):
                key = f"{item.id}:{index}"
                printed[key] = printed.get(key, 0) + 1
            if region.role == "brief" and not m.brief_complete(item, region.span):
                problems.append(f"page {page.number}: brief {item.id} would clip")

    problems.extend(_orphans(m, plan))
    problems.extend(_brief_problems(m, plan))
    problems.extend(_empty_ranges(plan))

    for key, count in sorted(printed.items()):
        if count > 1:
            problems.append(f"{key} prints {count} times")
    for item_id in scenario.all_item_ids():
        for index in range(len(scenario.item(item_id).body)):
            if f"{item_id}:{index}" not in printed:
                problems.append(f"{item_id}:{index} is not printed")
    return problems


def report(scenario: Scenario, plan: EditionPlan) -> dict[str, Any]:
    """The numbers to show next to the edition, including what is not proven."""
    m = Measure(scenario)
    scenario = m.scenario
    pages = []
    for page in plan.pages:
        capacity = m.capacity_for(page.number)
        pages.append(
            {
                "page": page.number,
                "device": page.device,
                "used": page.used_rows,
                "capacity": capacity,
                "blank": max(0, capacity - page.used_rows),
                "items": len({region.part.item_id for region in page.regions}),
                "briefs": sum(1 for r in page.regions if r.role == "brief"),
            }
        )
    devices = [page.device for page in plan.pages]
    repeats = sum(1 for a, b in pairwise(devices) if a == b)
    return {
        "pages": pages,
        "devices": devices,
        "adjacent_repeats": repeats,
        "blank_rows": sum(entry["blank"] for entry in pages),
        "short_pages": [entry for entry in pages[:-1] if entry["blank"] > 4],
        "coverage": len(plan.coverage()),
        "source_blocks": sum(len(scenario.item(i).body) for i in scenario.all_item_ids()),
        "removed_blocks": len(m.cleaning.removed),
    }


__all__ = ["check", "report"]
