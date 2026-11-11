"""Compare measured page candidates using explicit, limited attention proxies.

This workbench experiment reuses the shape paginator and production measurer.
It does not infer editorial importance or replace the production composer.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from ..model import Item, Scenario
from ..results import (
    COMPOSED,
    REFUSED,
    ExperimentResult,
    Page,
    Segment,
    page_ref,
)
from .shapes import SHAPES, WIDE, Shape, _block_item, _Pages, _paginate, _role, _role_of, _split

FAMILY = "editorial-candidates"
CAVEAT = (
    "Experimental measured page candidates, drawn by the existing workbench reader. "
    "The scores are crude structural proxies, not measured attention, artistic quality, "
    "accessibility or editorial importance. The reader does not draw the liked image-title "
    "pairing or edition-wide visual treatments. Source coverage counts block ranges, not "
    "every rendered word. The inherited paginator may reorder items within a section. "
    "This is not production composition."
)

# The first sheet puts the lead before the rail, not a brief across the top.
OPENING = Shape("opening-pair", "lead beside a short rail", 0, 8, 4, 2)
CANDIDATES = (SHAPES["eight-four"], SHAPES["seven-five"], WIDE)


def stranded_heading(item: Item, end: int) -> bool:
    """True when a placement stops on a subheading that has text after it.

    The rule exists so a story is never split *immediately after* a subheading: the
    reader loses the text the subheading introduces. A subheading that is the item's
    **last block** cannot strand anything — there is no following text in the source
    either. Treating it as stranded made an edition unprintable: three editorial
    profiles refused on the private snapshot because one story's final block is a
    heading, and every shape reported "printed nothing" for the tail.
    """
    if end < 0 or end >= len(item.body):
        return False
    if item.body[end].get("kind") != "heading":
        return False
    return end + 1 < len(item.body)


class HeadingSafePages(_Pages):
    """Never split a story immediately after a source subheading."""

    def take(self, item: Item, span: int, role: str, start: int, room: int) -> int:
        taken = super().take(item, span, role, start, room)
        while taken:
            end = start + taken - 1
            if (
                not stranded_heading(item, end)
                and self.height(item, span, role, start, end) <= room
            ):
                break
            taken -= 1
        return taken


@dataclass(frozen=True, slots=True)
class Profile:
    name: str
    label: str
    fill_weight: int
    crowd_weight: int
    continuation_weight: int
    split_weight: int
    split_preference: int
    teaser: bool = False
    """Offer an unstarted story as a teaser in the margin beside a continuation."""
    wide: bool = False
    """Continuations print at the full measure instead of the scored shapes."""


PROFILES = (
    Profile("editorial-calm", "Prefer split pages and fewer competing starts", 1, 24, 30, 4, 55),
    Profile("editorial-balanced", "Balance density, attention and split pages", 2, 12, 16, 4, 25),
    Profile("editorial-dense", "Use more of each measured page", 4, 3, 5, 2, 0),
    # Two studies, not scores: the same calm weights with one policy changed, so a
    # difference in the pages is the policy and not the tuning.
    Profile(
        "study-teaser",
        "Study: calm, with a teaser beside the continuation",
        1,
        24,
        30,
        4,
        55,
        teaser=True,
    ),
    Profile(
        "study-wide",
        "Study: calm, continuations at the full measure",
        1,
        24,
        30,
        4,
        55,
        wide=True,
    ),
)


def _brief_is_complete(pages: _Pages, item: Item, span: int) -> bool:
    """The reader's brief treatment can hide non-paragraph content or clip text."""
    if len(item.body) != 1 or item.body[0].get("kind") != "paragraph":
        return False
    display = pages.measurer.display(_block_item(pages.scenario, item), _role("brief"), span)
    brief = display.get("brief")
    return (
        isinstance(brief, dict)
        and not brief.get("truncated")
        and brief.get("text") == item.body[0].get("text")
    )


def _facts(page: Page, scenario: Scenario, capacity: int) -> dict[str, int]:
    """Describe geometry and story boundaries; do not claim these measure attention."""
    occupied = sum(s.rect.rows * s.rect.span for s in page.segments if s.rect)
    fill_percent = min(100, occupied * 100 // (capacity * 12))
    full = [s for s in page.segments if s.role not in {"brief", "rail", "support"}]
    new_stories = sum(s.block_start == 0 for s in full)
    brief_entries = len(
        {s.item_id for s in page.segments if s.role in {"brief", "rail", "support"}}
    )
    # A brief also presents a headline; count distinct items, not text fragments.
    competing = max(0, len({s.item_id for s in page.segments}) - 1)
    # A continuation lower on a page with a new story resembles the owner's concern.
    low_continuations = (
        sum(s.block_start > 0 and s.rect is not None and s.rect.row > 0 for s in full)
        if new_stories
        else 0
    )
    splits = sum(s.block_end < len(scenario.item(s.item_id).body) - 1 for s in full)
    return {
        "occupied_percent": fill_percent,
        "new_story_heads": new_stories,
        "brief_entries": brief_entries,
        "competing_heads": competing,
        "lower_continuations_with_new_story": low_continuations,
        "unfinished_parts": splits,
    }


def _score(facts: dict[str, int], profile: Profile, shape: Shape) -> int:
    return (
        profile.fill_weight * facts["occupied_percent"]
        - profile.crowd_weight * facts["competing_heads"]
        - profile.continuation_weight * facts["lower_continuations_with_new_story"]
        - profile.split_weight * facts["unfinished_parts"]
        + (profile.split_preference if shape.margin_span else 0)
    )


def _number_parts(pages: list[Page]) -> tuple[Page, ...]:
    """Number a story's printings, and leave pointers out of the count.

    A summary is not a part of the story. Counting one made the real opening
    "part 2", and the reader draws the plate only on part 1 — so a teaser on page
    1 silently suppressed the plate of the story that started on page 6, and the
    picture count in the document no longer matched the picture count on the page.
    """
    by_item: dict[str, list[Segment]] = {}
    for page in pages:
        for segment in page.segments:
            if segment.summary:
                continue
            by_item.setdefault(segment.item_id, []).append(segment)
    numbered = []
    for page in pages:
        segments = []
        for segment in page.segments:
            if segment.summary:
                segments.append(segment)
                continue
            parts = by_item[segment.item_id]
            segments.append(
                replace(segment, part=parts.index(segment) + 1, parts=len(parts))
            )
        numbered.append(replace(page, segments=tuple(segments)))
    return tuple(numbered)


def _segment_problem(scenario: Scenario, pages_of: Any, segment: Any) -> str:
    """Why this placed segment may not print, in one phrase. Empty means it may."""
    if segment.rect is None:
        return "a region with no box"
    if segment.rect.row + segment.rect.rows > pages_of.capacity:
        return "a region past the foot of the page"
    if stranded_heading(scenario.item(segment.item_id), segment.block_end):
        return "a page that stops on a subheading"
    if (
        segment.role in {"brief", "rail", "support"}
        and not segment.summary
        and not _brief_is_complete(
            pages_of, scenario.item(segment.item_id), segment.rect.span
        )
    ):
        # A brief that *stands for* a story must print it whole. A pointer is
        # allowed to clip: it says the story is coming, and the story prints in
        # full later (ADR draft, `summary` placements). The reader draws the same
        # clipped text either way; it has no truncation marker yet.
        return "a brief that would clip"
    return ""


def _page_problem(
    scenario: Scenario, pages_of: Any, shape: Shape, page: Page, stories: list[list[Any]]
) -> str:
    """Why this page may not print, in one phrase. Empty means it may."""
    if not page.segments:
        return "printed nothing"
    # Do not let a rail or a look-ahead story replace the next story.
    if stories and not any(s.item_id == stories[0][0].id for s in page.segments):
        return "left the next story off the page"
    broken = [_segment_problem(scenario, pages_of, s) for s in page.segments]
    broken = [why for why in broken if why]
    if broken:
        return "; ".join(sorted(set(broken)))
    return ""


def _refused(profile: Profile, warning: str) -> ExperimentResult:
    return ExperimentResult(
        name=profile.name,
        label=profile.label,
        caveat=CAVEAT,
        pages=(),
        warnings=(warning,),
        status=REFUSED,
    )


def compose(scenario: Scenario, profile: Profile) -> ExperimentResult:
    pages_of = HeadingSafePages(scenario)
    # The plate fallback: the same page model, measuring openings without the
    # promoted cover picture. Used only when the plate is what makes an opening
    # taller than a page; the picture then prints at its own block, in source order.
    pages: list[Page] = []
    decisions: list[str] = []
    choices: list[dict[str, Any]] = []
    roles = {
        item_id: _role_of(section, scenario.item(item_id))
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }
    section_of = {
        item_id: section.key
        for section in scenario.sections
        for block in section.blocks
        for item_id in block.item_ids
    }

    # A new section starts a new sheet; finish its stories before the next section.
    for section in scenario.sections:
        lead, briefs, other = _split(section, scenario)
        # A list or an oversized brief cannot use the reader's two-line brief treatment.
        promoted = [item for item in briefs if not _brief_is_complete(pages_of, item, 12)]
        for item in promoted:
            roles[item.id] = "story"
        stories: list[list[Any]] = [[item, 0] for item in [*lead, *other, *promoted]]
        briefs = [item for item in briefs if item not in promoted]
        teased: set[str] = set()
        while stories or briefs:
            first = not pages
            if first:
                offered = (OPENING, WIDE)
            elif profile.wide:
                # The study's one variable: every continuation runs the whole
                # measure, so the page has no margin to fill.
                offered = (WIDE,)
            else:
                offered = CANDIDATES
            # A teaser is an unstarted story printed as a pointer in the margin.
            # Never the story that is running, never the same story twice, and at
            # most one per page — the cap is what keeps a teaser a lure rather
            # than a contents list.
            teasers = (
                [
                    story
                    for story, cursor in stories[1:]
                    if cursor == 0 and story.id not in teased
                ][:1]
                if profile.teaser
                else []
            )
            trials: list[tuple[int, Shape, Page, dict[str, int], bool]] = []
            fallback_reasons: dict[str, str] = {}
            rejected: list[str] = []
            for shape in offered:
                page, _ = _paginate(
                    pages_of,
                    shape,
                    [list(story) for story in stories],
                    list(briefs),
                    roles,
                    section_of,
                    first=first,
                    teasers=teasers,
                )
                problem = _page_problem(scenario, pages_of, shape, page, stories)
                if problem:
                    rejected.append(f"{shape.name}: {problem}")
                    continue
                facts = _facts(page, scenario, pages_of.capacity)
                trials.append(
                    (_score(facts, profile, shape), shape, page, facts, True)
                )
            if not trials:
                # The plate is the first thing an immovable opening may give up: the
                # headline, deck and byline stay, and the picture prints at its own
                # block. Tried once per page — every shape failed for the same reason,
                # so retrying each of them with a second page model doubled the work
                # and made this run take minutes.
                opening = bool(stories) and stories[0][1] == 0
                if opening and scenario.item(stories[0][0].id).image:
                    # The trial model is the commit model: one story unplated, the
                    # rest measured as they were. A global no-plate model measured a
                    # page the composer would never print.
                    trial_model = pages_of.with_unplated(stories[0][0].id)
                    for shape in offered:
                        alternate, _ = _paginate(
                            trial_model,
                            shape,
                            [list(story) for story in stories],
                            list(briefs),
                            roles,
                            section_of,
                            first=first,
                            teasers=teasers,
                        )
                        problem = _page_problem(
                            scenario, trial_model, shape, alternate, stories
                        )
                        if problem:
                            rejected.append(f"{shape.name} without a plate: {problem}")
                            continue
                        facts = _facts(alternate, scenario, pages_of.capacity)
                        trials.append(
                            (_score(facts, profile, shape), shape, alternate, facts, False)
                        )
                        with_plate = pages_of.height(
                            stories[0][0], shape.main_span, roles[stories[0][0].id], 0, 0
                        )
                        text_only = trial_model.height(
                            stories[0][0], shape.main_span, roles[stories[0][0].id], 0, 0
                        )
                        # Kept with the trial, not appended here: the reason belongs to
                        # the treatment that is finally committed, and a shape that
                        # loses the score must not leave a decision behind.
                        fallback_reasons[shape.name] = (
                            f"opening without a plate on page {len(pages) + 1}: with the "
                            f"plate the opening measured {with_plate} rows of "
                            f"{pages_of.capacity}, without it {text_only}; the picture "
                            f"prints at its own block, in source order."
                        )
            if not trials:
                # A refusal that cannot name the unit and the constraint is not
                # diagnosable: "no candidate can place the next source unit" sent a
                # reviewer to the whole corpus. Name what was next and why every
                # shape refused it.
                unit = (
                    f"{stories[0][0].id} from block {stories[0][1]}"
                    if stories
                    else "the remaining briefs"
                )
                return _refused(
                    profile,
                    "No measured candidate can safely place the next source unit "
                    f"({unit}) on page {len(pages) + 1}; no partial edition was "
                    f"returned. Rejected shapes: {' | '.join(rejected) or 'none offered'}.",
                )
            best = max(trials, key=lambda trial: trial[0])
            _, chosen, page, facts, used_plate = best
            if not used_plate and chosen.name in fallback_reasons:
                decisions.append(fallback_reasons[chosen.name])
            if not used_plate:
                # The opening gave its plate up. That is a decision about the
                # *story*, because its later pages must be measured the same way:
                # a continuation measured with a plate charges the picture to a
                # plate no later part draws, and the picture then prints in
                # neither the plate nor the runs. It was lost.
                pages_of.unplated.add(stories[0][0].id)
            # The trial paginated copies, because a rejected shape must not eat the
            # queue. Paginating the *real* lists is what advances it — removing this
            # call left the loop re-planning page after page with the same material
            # (581,396 paginations in twenty seconds).
            page, _ = _paginate(
                pages_of,
                chosen,
                stories,
                briefs,
                roles,
                section_of,
                first=first,
                teasers=teasers,
            )
            for segment in page.segments:
                if segment.summary:
                    teased.add(segment.item_id)
                    decisions.append(
                        f"Page {len(pages) + 1}: teaser for {segment.item_id} in the "
                        f"{segment.rect.span}-column margin ({segment.rect.rows} rows "
                        f"measured); the story still prints in full, in source order."
                    )
            # Match visual left-to-right reading order when regions share a row.
            ordered = tuple(
                sorted(page.segments, key=lambda s: (s.rect.row, s.rect.col) if s.rect else (0, 0))
            )
            pages.append(replace(page, number=len(pages) + 1, segments=ordered, shape=chosen.name))
            candidates = [
                {"shape": shape.name, "score": score, **values}
                for score, shape, _, values, _used in trials
            ]
            choices.append(
                {
                    "page": len(pages),
                    "reason": {
                        "kind": "layout",
                        "code": "candidate_score",
                        "params": {
                            "profile": profile.name,
                            "selected": chosen.name,
                            "candidates": candidates,
                            "weights": {
                                "fill": profile.fill_weight,
                                "crowd": profile.crowd_weight,
                                "continuation": profile.continuation_weight,
                                "unfinished": profile.split_weight,
                                "split_preference": profile.split_preference,
                            },
                        },
                    },
                }
            )
            decisions.append(
                f"Page {len(pages)}: {chosen.name}; "
                f"{facts['occupied_percent']}% measured grid area, "
                f"{facts['competing_heads']} additional item headlines, "
                f"{facts['lower_continuations_with_new_story']} lower continuations "
                "with a new story."
            )

    pages, pointers, unresolved = _resolve_pointers(pages)
    for pointer in pointers:
        # A pointer is a decision with a shape, not a sentence: the invariant is
        # that reasons are {kind, code, params}. The prose note stays readable.
        choices.append(
            {
                "page": pointer["page"],
                "reason": {
                    "kind": "layout",
                    "code": "summary_pointer",
                    "params": {
                        "item": pointer["item"],
                        "page": pointer["page"],
                        "span": pointer["span"],
                        "rows": pointer["rows"],
                        "resolves_on_page": pointer["resolves_on_page"],
                    },
                },
            }
        )
        decisions.append(
            f"Page {pointer['page']}: teaser for {pointer['item']} in the "
            f"{pointer['span']}-column margin ({pointer['rows']} rows measured); "
            f"the story starts on page {pointer['resolves_on_page']} and prints in full."
        )
    return ExperimentResult(
        name=profile.name,
        label=profile.label,
        caveat=CAVEAT,
        pages=_number_parts(pages),
        decisions=tuple(decisions),
        warnings=tuple(
            f"{item}: a teaser did not resolve to a full printing" for item in unresolved
        ),
        metrics={"page_choices": choices},
        status=COMPOSED,
    )


def _resolve_pointers(
    pages: list[Page],
) -> tuple[list[Page], list[dict[str, Any]], list[str]]:
    """Name the page each summary points to, and refuse a pointer to nowhere.

    The resolution is a property of the whole edition, not of the page that prints
    the teaser: the story starts later. A summary whose story never prints is a
    defect the composer reports, not a pointer a reader can follow.
    """
    first_full: dict[str, int] = {}
    for page in pages:
        for segment in page.segments:
            if not segment.summary:
                first_full.setdefault(segment.item_id, page.number)
    resolved: list[Page] = []
    pointers: list[dict[str, Any]] = []
    unresolved: list[str] = []
    for page in pages:
        segments = []
        for segment in page.segments:
            if not segment.summary:
                segments.append(segment)
                continue
            target = first_full.get(segment.item_id)
            if target is None or target <= page.number:
                # A pointer to the same page, or to nothing, is not a pointer.
                unresolved.append(segment.item_id) if target is None else None
                continue
            segments.append(
                replace(segment, pointer=_page_ref_for(target))
            )
            pointers.append(
                {
                    "page": page.number,
                    "item": segment.item_id,
                    "span": segment.span,
                    "rows": segment.rect.rows if segment.rect else 0,
                    "resolves_on_page": _page_ref_for(target),
                }
            )
        changed = segments != list(page.segments)
        resolved.append(replace(page, segments=tuple(segments)) if changed else page)
    return resolved, pointers, unresolved


def _page_ref_for(number: int) -> str:
    return page_ref(number)


@dataclass(frozen=True, slots=True)
class Experiment:
    profile: Profile

    @property
    def NAME(self) -> str:
        return self.profile.name

    @property
    def LABEL(self) -> str:
        return self.profile.label

    @property
    def CAVEAT(self) -> str:
        return CAVEAT

    def compose(self, scenario: Scenario) -> ExperimentResult:
        return compose(scenario, self.profile)


EXPERIMENTS = {profile.name: Experiment(profile) for profile in PROFILES}
