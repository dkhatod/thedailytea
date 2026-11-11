"""The outside judge: does this edition pass, and by how much?

The planner must not grade itself. This module reads a finished plan and answers
the questions the brief names, each as a named check with the number behind it, so
a failure says *which* claim broke instead of "looks worse".

Two of the checks cannot be read from the plan: whether the paper draws what it
promised. `drift` carries that answer from the browser probe; when the probe has
not run, the verdict says so and the check is `unknown`, never `pass`.

The judge is also the studio's yardstick: every artist's study and every
designer's edition goes through the same function, so a contact sheet compares
like with like.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, Literal

from ..model import Scenario
from .devices import FALLBACK_DEVICE
from .measure import Measure
from .plan import EditionPlan
from .verify import check, report

State = Literal["pass", "fail", "unknown"]

FILL_TARGET = 0.92
"""Rows used over rows offered, across a whole edition.

Reported, not gated. The owner decided that a page whose next block cannot fit its
room prints short and records the reason, so "92% of the rows" would fail a paper
that did the right thing with the material it had. The gate is `unexplained_gaps`:
a short page must have a reason. This number is what the wall shows and what a
curator watches over time.
"""

GAP_TARGET = 6
"""Rows a page may leave unused at its foot, except the edition's last page."""

CELLS_TARGET = 0.72
"""Page cells (span by rows) a body page must print. Rows alone reward a page that
prints one column of a two-column band."""

DRIFT_TARGET_PX = 4
"""How far a drawn region may sit from the rows the plan charged it."""


@dataclass(frozen=True, slots=True)
class Check:
    """One claim about the edition, and the number that decides it."""

    name: str
    state: State
    detail: str

    @property
    def passed(self) -> bool:
        return self.state == "pass"


@dataclass(frozen=True, slots=True)
class Verdict:
    name: str
    checks: tuple[Check, ...]
    numbers: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return all(check.state != "fail" for check in self.checks)

    @property
    def proven(self) -> bool:
        return all(check.state == "pass" for check in self.checks)

    def worst(self, count: int = 4) -> tuple[Check, ...]:
        """The checks a reader of the verdict should look at first."""
        order = {"fail": 0, "unknown": 1, "pass": 2}
        return tuple(sorted(self.checks, key=lambda check: order[check.state])[:count])

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "passed": self.passed,
            "proven": self.proven,
            "checks": [
                {"name": check.name, "state": check.state, "detail": check.detail}
                for check in self.checks
            ],
            "numbers": self.numbers,
        }


def _fill(scenario: Scenario, plan: EditionPlan) -> dict[str, Any]:
    m = Measure(scenario)
    used = sum(page.used_rows for page in plan.pages)
    offered = sum(m.capacity_for(page.number) for page in plan.pages)
    gaps = [(page.number, m.capacity_for(page.number) - page.used_rows) for page in plan.pages]
    # The edition's last page is allowed to close short; every other page must say
    # why it does. A page no longer has to be full — the owner agreed that a page
    # whose material is spent prints short and records the reason — so the check is
    # that a short page explains itself, not that no page is ever short.
    inner = gaps[:-1]
    unexplained = [
        number
        for number, gap in inner
        if gap > GAP_TARGET and plan.pages[number - 1].role_reason is None
    ]
    # The edition's last page is allowed to close short, so fill is measured on
    # the pages that must be full. Counting the last page would grade the paper on
    # where its material happened to end.
    # A one-page edition has no page that must be full: the only page is also the
    # last one, and the last page may close short. Grading it by fill would fail a
    # paper for printing a two-block notice on a sheet, which is the honest answer
    # to that material. It is reported, not graded.
    graded = plan.pages[:-1] if len(plan.pages) > 1 else []
    body_used = sum(page.used_rows for page in graded)
    body_offered = sum(m.capacity_for(page.number) for page in graded)
    # Rows alone cannot see a page that prints one column of a two-column band: it
    # scores full while half the measure is blank. Cells measure the paper.
    # The masthead, the department band and the folio are printed furniture, not
    # empty paper. Counting them as empty made every page one understate itself by
    # a quarter and made the metric blame the composer for the newspaper's own frame.
    cells_used = sum(
        sum(region.span * region.rows for region in page.regions)
        + m.top_rows(page.number) * 12
        + 12
        for page in graded
    )
    cells_offered = sum(12 * m.capacity_for(page.number) for page in graded)
    empty_band = [
        page.number
        for page in plan.pages[:-1]
        # A whole half of the sheet with nothing on it. Two columns ending at
        # different heights is ordinary typography, so only a full column band
        # counts as a blank band.
        if not any(region.col < 6 for region in page.regions)
        or not any(region.col >= 6 for region in page.regions)
    ]
    # `docs/paper-page-design.md` rule 11: a page with a story places its largest
    # block first. Two stories at the same rank, one above the other, take
    # attention from each other — the owner's own objection.
    flat: list[int] = []
    for page in plan.pages:
        stories = [
            region
            for region in page.regions
            if region.role in {"lead", "story", "continuation"} and region.rows > 4
        ]
        if len(stories) < 2:
            continue
        ranked = sorted(stories, key=lambda region: region.row)
        top = ranked[0]
        same = [
            region
            for region in ranked[1:]
            if region.type_role == top.type_role and region.row < top.bottom
        ]
        if same:
            flat.append(page.number)
    from . import kinds as kinds_mod
    from . import roles as roles_mod

    visual = any(
        kinds_mod.of(scenario.item(region.part.item_id)).name in {"picture-story", "video", "audio"}
        for page in plan.pages
        for region in page.regions
    )
    sequence = roles_mod.sequence_problems(plan.pages, visual_kind=visual)
    return {
        "sequence": sequence,
        "sequence_notes": roles_mod.sequence_notes(plan.pages),
        "roles": [page.role for page in plan.pages],
        "flat": flat,
        "fill": round(body_used / body_offered, 4) if body_offered else 1.0,
        "single_page": len(plan.pages) == 1,
        "cells": round(cells_used / cells_offered, 4) if cells_offered else 1.0,
        "empty_band": empty_band,
        "fill_all": round(used / offered, 4) if offered else 0.0,
        "close": round(plan.pages[-1].used_rows / m.capacity_for(plan.pages[-1].number), 4)
        if plan.pages
        else 0.0,
        "used": used,
        "offered": offered,
        "pages": len(plan.pages),
        "gaps": gaps,
        "unexplained_gaps": unexplained,
        "worst_gap": max((gap for _, gap in inner), default=0),
    }


def _unexplained_degradation(plan: EditionPlan) -> tuple[str, ...]:
    """Pages the last resort printed that cannot say why.

    A page the last resort filled and explained is a page the paper chose; a page
    with nothing to say is a hole in the voice (owner's decision).
    """
    return tuple(
        f"page {page.number}: {page.device} with no reason"
        for page in plan.pages
        if page.device == FALLBACK_DEVICE and page.role_reason is None
    )


def _look_gaps(plan: EditionPlan) -> tuple[dict[str, Any], ...]:
    """Pages printed with a device the look never named: a curation finding."""
    return tuple(
        reason
        for reason in (plan.meta.get("fallbacks") or ())
        if reason.get("kind") == "look"
    )


def _planner_fallbacks(plan: EditionPlan) -> tuple[dict[str, Any], ...]:
    """Pages the planner had to degrade to the last-resort layout: a safety defect."""
    return tuple(
        reason
        for reason in (plan.meta.get("fallbacks") or ())
        if reason.get("kind") != "look"
    )


def judge(
    scenario: Scenario,
    plan: EditionPlan,
    *,
    drift: Iterable[dict[str, Any]] | None = None,
) -> Verdict:
    """Every claim in the brief, checked against this one edition.

    `drift` is the browser probe's answer: one record per page with the worst
    drawn-minus-planned height and where it happened.
    """
    problems = check(scenario, plan)
    facts = report(scenario, plan)
    measure = _fill(scenario, plan)

    coverage = facts["coverage"] == facts["source_blocks"] and not any(
        "is not printed" in issue or ("prints" in issue and "times" in issue) for issue in problems
    )
    structural = [
        issue
        for issue in problems
        if "overlap" in issue
        or "reaches row" in issue
        or "over the masthead" in issue
        or "does not exist" in issue
        or "would clip" in issue
        or "resumes at" in issue
        or "starts at" in issue
        or "unprinted" in issue
    ]
    stranded = [issue for issue in problems if "stops on the subheading" in issue]
    under_story = [
        issue for issue in problems if "puts a continuation under a new story" in issue
    ] or _continuation_under_story(scenario, plan)

    checks = [
        Check(
            "coverage",
            "pass" if coverage else "fail",
            f"{facts['coverage']} of {facts['source_blocks']} source blocks printed once",
        ),
        Check(
            "structure",
            "pass" if not structural else "fail",
            "no overlap, no page overrun, no clipped brief"
            if not structural
            else "; ".join(structural[:3]),
        ),
        Check(
            "headings",
            "pass" if not stranded else "fail",
            "no part stops on a subheading" if not stranded else "; ".join(stranded[:3]),
        ),
        Check(
            "continuations",
            "pass" if not under_story else "fail",
            "no continuation printed under a new story"
            if not under_story
            else "; ".join(under_story[:3]),
        ),
        Check(
            "sequence",
            "pass" if not measure["sequence"] else "fail",
            "; ".join(measure["sequence"])
            if measure["sequence"]
            else "the edition opens, changes pace and closes deliberately",
        ),
        Check(
            "hierarchy",
            "pass" if not measure["flat"] else "fail",
            "the top story carries the largest rank on its page"
            if not measure["flat"]
            else f"pages {measure['flat']} set two stories at one rank, top first",
        ),
        Check(
            "cells",
            "pass" if measure["cells"] >= CELLS_TARGET else "fail",
            "one page, not graded on cells: the last page may close short"
            if measure.get("single_page")
            else (f"{measure['cells']:.0%} of the page cells printed, target {CELLS_TARGET:.0%}"),
        ),
        Check(
            "gaps",
            "pass" if not measure["unexplained_gaps"] else "fail",
            (
                f"worst page ends {measure['worst_gap']} rows short; "
                f"{len(measure['unexplained_gaps'])} without a reason"
            ),
        ),
        Check(
            "fallbacks",
            "pass" if not _unexplained_degradation(plan) else "fail",
            "every page used a curated device"
            if not _planner_fallbacks(plan)
            else (
                f"{len(_planner_fallbacks(plan))} page(s) fell back to a plain layout; "
                f"{len(_look_gaps(plan))} needed a device the look did not name"
            ),
        ),
        _drift_check(drift),
    ]
    numbers = {
        **measure,
        # Safety and curation are counted apart. A page that fell back to a plain
        # layout is the planner degrading; a page that printed a device its look
        # never named is the look being too narrow for the kind. Marking both as
        # "fail" told a reader the paper was unsafe when the look was incomplete.
        "fallbacks": len(_planner_fallbacks(plan)),
        "look_gaps": len(_look_gaps(plan)),
        "adjacent_repeats": facts["adjacent_repeats"],
        "devices": facts["devices"],
    }
    return Verdict(name=plan.name, checks=tuple(checks), numbers=numbers)


def _continuation_under_story(scenario: Scenario, plan: EditionPlan) -> list[str]:
    """A lower continuation under a story that starts on the same page competes.

    The planner refuses this, so the check exists for plans that did not come from
    it: a target, a stored plan, or a hand edit.
    """
    issues: list[str] = []
    for page in plan.pages:
        starts = [
            region
            for region in page.regions
            if region.role in {"story", "lead"} and region.part.start == 0
        ]
        if not starts:
            continue
        first = min(region.row for region in starts)
        for region in page.regions:
            if (
                region.role == "continuation"
                and region.row > first
                and all(region.part.item_id != start.part.item_id for start in starts)
            ):
                issues.append(
                    f"page {page.number}: continuation of {region.part.item_id} "
                    f"under a story that starts on the same page"
                )
    return issues


def _drift_check(drift: Iterable[dict[str, Any]] | None) -> Check:
    if drift is None:
        return Check(
            "drift",
            "unknown",
            "the browser probe has not run; the plan's own rows are not proof of the drawn page",
        )
    rows = list(drift)
    if not rows:
        return Check("drift", "unknown", "the probe reported no pages")
    worst = max(rows, key=lambda row: row.get("worst", 0))
    over = [row for row in rows if row.get("worst", 0) > DRIFT_TARGET_PX]
    if over:
        return Check(
            "drift",
            "fail",
            f"{len(over)} of {len(rows)} pages draw taller than planned, worst "
            f"+{worst.get('worst')}px on page {worst.get('page')} ({worst.get('where', '')})",
        )
    return Check(
        "drift",
        "pass",
        f"every region drew within {DRIFT_TARGET_PX}px of its plan ({len(rows)} pages)",
    )


@dataclass(frozen=True, slots=True)
class Sheet:
    """One cell of the studio: an artist's vocabulary, a designer's edition."""

    artist: str
    designer: str
    scenario: str
    verdict: Verdict | None
    error: str = ""

    @property
    def fill(self) -> float:
        return float(self.verdict.numbers["fill"]) if self.verdict else 0.0

    @property
    def pages(self) -> int:
        return int(self.verdict.numbers["pages"]) if self.verdict else 0


def table(sheets: list[Sheet]) -> str:
    """The contact sheet as text, so a run can be read without a browser."""
    width = max((len(sheet.artist) for sheet in sheets), default=10)
    lines = []
    for sheet in sheets:
        if sheet.verdict is None:
            lines.append(f"{sheet.artist:<{width}}  {sheet.designer:<18}  FAILED  {sheet.error}")
            continue
        verdict = sheet.verdict
        state = "pass" if verdict.passed else "FAIL"
        lines.append(
            f"{sheet.artist:<{width}}  {sheet.designer:<18}  {verdict.numbers['pages']:2} pages  "
            f"{verdict.numbers['fill']:.0%} fill  gaps {verdict.numbers['worst_gap']:2}  "
            f"repeats {verdict.numbers['adjacent_repeats']}  {state}"
        )
    return "\n".join(lines)


__all__ = [
    "DRIFT_TARGET_PX",
    "FILL_TARGET",
    "GAP_TARGET",
    "Check",
    "Sheet",
    "Verdict",
    "judge",
    "table",
]
