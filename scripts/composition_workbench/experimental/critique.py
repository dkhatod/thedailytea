"""The critic: what a reader would say about this paper, in sentences.

The judge answers "is it sound" with pass or fail. The critic answers a different
question: *is it worth reading, and what is wrong with it?* It names a fault, the
pages that carry it, and a sentence a person can disagree with. A score is not
arguable; a sentence is. That is the point — the owner's visual review needs
something to argue with, not a number to accept.

Three rules keep the critic honest:

- **A fault is a claim about the paper, not about the engine.** "Pages 4 and 5
  both open quietly" is a reading; "role_repeat = 2" is a counter.
- **Every fault cites pages.** A complaint that cannot say where it happens is
  not yet a complaint.
- **The paper is also allowed to be good.** Praise is the same shape as blame, so
  a candidate that wins does so on named strengths and not merely on fewer
  deductions. A critic that only subtracts turns every edition into the same
  cautious paper.

The vocabulary is small on purpose. Each term below is a way a newspaper page
fails a reader, and each one is already fought for by a rule, an ADR or the
owner's own words, so the critic cannot invent a standard nobody agreed to.

Nothing here composes, measures or draws. It reads a finished plan.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from . import roles as roles_mod
from .measure import Measure
from .plan import EditionPlan, PagePlan

STORY_ROLES = frozenset({"lead", "story", "continuation"})
"""The regions that carry a story's own text. A rail entry and a tile do not."""


@dataclass(frozen=True, slots=True)
class Verdict:
    """One thing the critic has to say, with the pages that earned it."""

    code: str
    """The structured code, in the project's reason vocabulary."""
    pages: tuple[int, ...]
    """Where the reader meets it. Never empty: a complaint needs a location."""
    sentence: str
    """The claim, in the owner's language. It must be falsifiable by looking."""
    weight: int
    """What it is worth to the edition's rank. Positive is a strength."""

    @property
    def is_strength(self) -> bool:
        return self.weight > 0

    def as_json(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "pages": list(self.pages),
            "sentence": self.sentence,
            "weight": self.weight,
        }


@dataclass(frozen=True, slots=True)
class Critique:
    """A paper, read. The faults, the strengths, and one rank."""

    name: str
    pages: int
    verdicts: tuple[Verdict, ...]

    @property
    def faults(self) -> tuple[Verdict, ...]:
        return tuple(v for v in self.verdicts if not v.is_strength)

    @property
    def strengths(self) -> tuple[Verdict, ...]:
        return tuple(v for v in self.verdicts if v.is_strength)

    @property
    def score(self) -> int:
        return sum(v.weight for v in self.verdicts)

    def worst(self) -> Verdict | None:
        return min(self.faults, key=lambda v: v.weight, default=None)

    def report(self) -> str:
        """The critique as a reviewer reads it: rank, then blame, then praise."""
        lines = [f"{self.name}: {self.score:+d} over {self.pages} pages"]
        for verdict in self.faults:
            pages = _pages(verdict.pages)
            weight = abs(verdict.weight)
            lines.append(
                f"  -{weight:>3}  {verdict.code:<14} {pages}  {verdict.sentence}"
            )
        for verdict in self.strengths:
            pages = _pages(verdict.pages)
            lines.append(
                f"  +{verdict.weight:>3}  {verdict.code:<14} {pages}  {verdict.sentence}"
            )
        return "\n".join(lines)


def _pages(numbers: tuple[int, ...]) -> str:
    return "page " + ", ".join(str(n) for n in numbers) if len(numbers) == 1 else (
        "pages " + ", ".join(str(n) for n in numbers)
    )


def _title(m: Measure, item_id: str) -> str:
    """The story's name when the scenario holds it, its id when it does not.

    A critique is written for a person, so it names the story. A plan built by a
    test may carry an id the scenario never had; the critic must not raise.
    """
    try:
        return m.scenario.item(item_id).title
    except KeyError:
        return item_id


def _owns_gesture(page: PagePlan) -> bool:
    return page.device in roles_mod.VISUAL_DEVICES


def _story_spans(page: PagePlan) -> list[tuple[int, int]]:
    """(row, span) for the regions that carry a story's own headline."""
    return [
        (region.row, region.span)
        for region in page.regions
        if region.role in STORY_ROLES
    ]


def _unled(m: Measure, plan: EditionPlan) -> list[int]:
    """A page whose widest story does not open the page: nothing leads it.

    Two stories may share the top band — a lead and a narrower story beside it —
    so the fault is not "a narrow story is at the top". The fault is that the
    widest story sits *below* a narrower one, which makes the page read in the
    wrong order. The band a story starts in is its row, not its height.
    """
    out: list[int] = []
    for page in plan.pages:
        stories = _story_spans(page)
        if len(stories) < 2:
            continue
        top_row = min(row for row, _span in stories)
        widest = max(span for _row, span in stories)
        opening = [row for row, span in stories if span == widest]
        if min(opening) > top_row:
            out.append(page.number)
    return out


def _tail(plan: EditionPlan) -> dict[str, tuple[int, int]]:
    """item -> (page, blocks) for the last part a story prints, when it continues."""
    last: dict[str, tuple[int, int, bool, int]] = {}
    for page in plan.pages:
        for region in page.regions:
            if region.role not in STORY_ROLES:
                continue
            part = region.part
            seen = last.get(part.item_id)
            continued = part.start > 0 or bool(seen and seen[2])
            if seen is None or part.end > seen[0]:
                last[part.item_id] = (part.end, part.blocks(), continued, page.number)
    return {
        item: (page, blocks) for item, (_end, blocks, continued, page) in last.items()
        if continued and blocks < 3
    }


def _orphans(plan: EditionPlan) -> list[int]:
    """A story's last part that is too small to be a part.

    Three blocks is the floor: below it the reader turns a page to finish one
    paragraph, and the page they turned to was spent on a jump, not on reading.
    A story printed in one part cannot be orphaned; the fault is a thin tail.
    """
    return sorted({page for page, _blocks in _tail(plan).values()})


def _gesture_pages(plan: EditionPlan) -> list[int]:
    return [page.number for page in plan.pages if _owns_gesture(page)]


def _role_runs(pages: tuple[PagePlan, ...]) -> list[tuple[str, int, int]]:
    """Runs of consecutive pages that do the same job, as (role, first, last)."""
    runs: list[tuple[str, int, int]] = []
    for page in pages:
        role = page.role or "unroled"
        if runs and runs[-1][0] == role:
            runs[-1] = (role, runs[-1][1], page.number)
        else:
            runs.append((role, page.number, page.number))
    return runs


def _same_story(pages: tuple[PagePlan, ...], first: int, last: int) -> bool:
    """Whether a run of pages carries one story through, rather than two.

    Three quiet pages over one long read is a measure kept, not a rhythm lost;
    the reader is inside a story. Two quiet pages about different stories is a
    paper with no change of pace. The critic must tell those apart.
    """
    printed: list[set[str]] = []
    for page in pages:
        if not first <= page.number <= last:
            continue
        printed.append(
            {region.part.item_id for region in page.regions if region.role in STORY_ROLES}
        )
    if len(printed) < 2:
        return False
    return bool(set.intersection(*printed))


def critique(m: Measure, plan: EditionPlan, *, name: str = "") -> Critique:
    """Read the paper the way a person does: page by page, then across pages."""
    pages = plan.pages
    if not pages:
        return Critique(name or plan.name, 0, ())
    verdicts: list[Verdict] = []
    capacity = {page.number: m.capacity_for(page.number) for page in pages}
    gaps = {page.number: capacity[page.number] - page.used_rows for page in pages}

    # ---- one page at a time
    unled = _unled(m, plan)
    if unled:
        verdicts.append(
            Verdict(
                "unled",
                tuple(unled),
                "the page sets a narrow story above a wider one, so nothing leads it",
                -30,
            )
        )
    slim = [
        page.number
        for page in pages[:-1]
        if gaps[page.number] > 6 and page.role_reason is None
    ]
    if slim:
        verdicts.append(
            Verdict(
                "hollow",
                tuple(slim),
                "the page ends short of the foot and does not say why",
                -22,
            )
        )
    crowded = [page.number for page in pages if len(_story_spans(page)) > 3]
    if crowded:
        verdicts.append(
            Verdict(
                "crowded",
                tuple(crowded),
                "four headlines compete on one sheet; a page holds two or three",
                -26,
            )
        )

    # ---- the story's own shape, across pages
    orphans = _orphans(plan)
    if orphans:
        tails = _tail(plan)
        smallest = min(tails.items(), key=lambda pair: pair[1][1])
        title = _title(m, smallest[0])
        verdicts.append(
            Verdict(
                "orphaned",
                tuple(orphans),
                f"“{title}” ends in {smallest[1][1]} block"
                f"{'' if smallest[1][1] == 1 else 's'} on page {smallest[1][0]}; "
                "the turn bought a paragraph, not a reading",
                -32,
            )
        )

    # ---- the sequence: what a reader remembers is the rhythm
    runs = _role_runs(pages)
    monotone = [
        (first, last)
        for _role, first, last in runs
        if last > first and not _same_story(pages, first, last)
    ]
    if monotone:
        where = tuple(number for first, last in monotone for number in range(first, last + 1))
        verdicts.append(
            Verdict(
                "monotone",
                where,
                f"pages {monotone[0][0]}-{monotone[0][1]} do the same job twice, "
                "with no change of pace",
                -40,
            )
        )
    gestures = _gesture_pages(plan)
    shouted = [
        (first, second)
        for first, second in pairwise(gestures)
        if second == first + 1
    ]
    if shouted:
        verdicts.append(
            Verdict(
                "shouted",
                tuple(number for pair in shouted for number in pair),
                "two pages in a row give pictures the whole gesture; "
                "neither reads as a moment",
                -48,
            )
        )
    if len({page.role or "unroled" for page in pages}) < 3 and len(pages) >= 4:
        verdicts.append(
            Verdict(
                "flat",
                tuple(page.number for page in pages),
                "the edition uses fewer than three page jobs, so every page reads the same",
                -38,
            )
        )
    last = pages[-1]
    if last.role != "close":
        verdicts.append(
            Verdict(
                "unended",
                (last.number,),
                "the paper stops rather than closes; the last page does not know it is last",
                -44,
            )
        )

    # ---- what the paper earned, stated as plainly as what it lost
    opening = pages[0]
    if opening.role in {"arrival", "whole"}:
        stories = _story_spans(opening)
        widest = max((span for _row, span in stories), default=0)
        top = min((row for row, _span in stories), default=0)
        opens = any(span == widest and row == top for row, span in stories)
        if widest >= 8 and opens:
            verdicts.append(
                Verdict(
                    "led",
                    (opening.number,),
                    "the opening page has one story that leads and the width to say so",
                    30,
                )
            )
    changes = len(runs) - 1
    if changes >= 2:
        verdicts.append(
            Verdict(
                "changed-pace",
                tuple(first for _role, first, _last in runs[1:]),
                f"the paper changes pace {changes} times instead of printing one rhythm",
                8 * min(changes, 4),
            )
        )
    if len(gestures) == 1 and gestures[0] > 1:
        verdicts.append(
            Verdict(
                "one-gesture",
                tuple(gestures),
                "one page carries the edition's gesture, and it is not the opening",
                26,
            )
        )
    immersion = [
        page.number
        for page in pages
        if sum(
            region.part.end - region.part.start
            for region in page.regions
            if region.role in STORY_ROLES
        )
        >= 8
    ]
    if immersion:
        verdicts.append(
            Verdict(
                "immersed",
                tuple(immersion),
                "a story gets a page to itself, so the reader stays in one measure",
                18,
            )
        )
    if last.role == "close":
        verdicts.append(
            Verdict(
                "closed",
                (last.number,),
                "the last page closes the paper instead of stopping it",
                24,
            )
        )

    return Critique(name or plan.name, len(pages), tuple(verdicts))


def compare(a: Critique, b: Critique) -> list[str]:
    """Which paper a reader would keep, and on which sentences.

    Two critiques of the same material describe the same reader having two
    different mornings. The comparison may only speak in terms both critiques
    share or one holds alone, and it must say which page it means.
    """
    left = {verdict.code: verdict for verdict in a.verdicts}
    right = {verdict.code: verdict for verdict in b.verdicts}
    lines: list[str] = []
    for code in sorted(set(left) | set(right)):
        one, two = left.get(code), right.get(code)
        if one and two and one.weight == two.weight:
            continue
        if one and not two:
            lines.append(f"{a.name} alone: {one.sentence} ({_pages(one.pages)})")
        elif two and not one:
            lines.append(f"{b.name} alone: {two.sentence} ({_pages(two.pages)})")
        elif one.weight > two.weight:
            lines.append(
                f"{a.name} wins on {code}: {_pages(one.pages)} against {_pages(two.pages)}"
            )
        else:
            lines.append(
                f"{b.name} wins on {code}: {_pages(two.pages)} against {_pages(one.pages)}"
            )
    if a.score == b.score:
        lines.append(
            f"a dead heat at {a.score:+d}: the difference is taste, so look at both"
        )
    else:
        winner, loser = (a, b) if a.score > b.score else (b, a)
        lines.append(f"{winner.name} leads by {winner.score - loser.score} points")
    return lines


def rank(critiques: tuple[Critique, ...]) -> tuple[Critique, ...]:
    """Best first. The rank is a reading aid, never a decision."""
    return tuple(sorted(critiques, key=lambda c: (-c.score, c.name)))
