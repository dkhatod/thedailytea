"""Plan a whole edition, not a page at a time.

A state is the material still to print: every story part and every brief of the
edition, in reading order, tagged with its department. A move is one page. The
cost of a sequence is what the artist's look says the pages are worth plus what
the edition wastes, and one more page is expensive.

That shape is what lets a department start on a sheet the last one ended short of
(`docs/paper-page-design.md`, ADR-0018): the search keeps the alternative where a
page ends early, because it can see the opening that fits in the room left. A
greedy planner cannot, and a per-section planner cannot either — both would have
to commit to the short page before they knew what filled it.

The search is a beam, because the number of ways to split an edition across pages
is exponential. Eight states expanded one page at a time keeps every alternative
that is still plausible and costs a fraction of a second on the corpora.

Nothing here decides taste. It asks `rules` what a page is worth and `Measure`
what a page costs; the numbers come from the same place the drawing obeys.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import Any

from ..model import Item, Scenario
from . import roles, rules, terms
from .devices import (
    BAND_ROWS,
    Draft,
    PageState,
    Pending,
    close_foot,
    department_tail,
)
from .measure import Measure
from .plan import Label, PagePlan, Region

BEAM = 8
"""States kept per page. Eight is enough to hold the alternatives that matter and
small enough to stay instant."""

TAIL_DEVICE = "department-open"

ROOM_FOR_NEXT = 8
"""Rows a page may leave blank when another department follows it. Beyond this the
room is either opened for the next department or the page is not planned — a
sheet that ends two-thirds full while the paper continues is the waste the owner
named."""


@dataclass(frozen=True, slots=True)
class Route:
    """One page of a candidate plan, with the numbers that decided it."""

    page: PagePlan
    used: int
    capacity: int
    items: int
    briefs: int
    device: str
    reason: dict[str, Any] | None = None
    labels: tuple[Label, ...] = ()
    """Departments that start inside this page, above their material."""

    @property
    def page_plan(self) -> PagePlan:
        if not self.labels:
            return self.page
        return replace(self.page, labels=self.labels)


@dataclass(frozen=True, slots=True)
class Queue:
    """Everything the edition still has to print, in reading order."""

    names: tuple[str, ...]
    stories: tuple[Pending, ...]
    briefs: tuple[tuple[Item, int], ...]
    section: int = 0

    @classmethod
    def of(cls, scenario: Scenario, sections: list[tuple[str, list[Pending], list[Item]]]) -> Queue:
        stories: list[Pending] = []
        briefs: list[tuple[Item, int]] = []
        names: list[str] = []
        for index, (name, pending, brief_items) in enumerate(sections):
            names.append(name)
            stories.extend(_tag(pending, index))
            briefs.extend((item, index) for item in brief_items)
        return cls(tuple(names), tuple(stories), tuple(briefs))

    @property
    def done(self) -> bool:
        return not self.stories and not self.briefs

    def skip_empty(self) -> Queue:
        """Move to the next department that still has material."""
        section = self.section
        while section < len(self.names) and not any(self.of_section(section)):
            section += 1
        return Queue(self.names, self.stories, self.briefs, section)

    def of_section(self, section: int) -> tuple[tuple[Pending, ...], tuple[Item, ...]]:
        return (
            tuple(part for part in self.stories if part.section == section),
            tuple(item for item, index in self.briefs if index == section),
        )

    def section_name(self, section: int) -> str:
        return self.names[section] if section < len(self.names) else ""

    def with_page(
        self, section: int, stories: tuple[Pending, ...], briefs: tuple[Item, ...]
    ) -> Queue:
        """The queue after a page printed some of `section`'s material.

        `briefs` is what the page left unprinted, so the section's briefs that are
        no longer in it are the ones the page used.
        """
        left = {item.id for item in briefs}
        remaining = tuple(
            (item, index)
            for item, index in self.briefs
            if not (index == section and item.id not in left)
        )
        return Queue(
            self.names,
            (*stories, *(part for part in self.stories if part.section > section)),
            remaining,
            section,
        )


def _tag(pending: Iterable[Pending], section: int) -> list[Pending]:
    return [Pending(part.item_id, part.start, part.role, part.part, section) for part in pending]


@dataclass
class _Node:
    queue: Queue
    routes: tuple[Route, ...] = ()
    cost: int = 0
    waste: int = 0
    fallbacks: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    @property
    def done(self) -> bool:
        return self.queue.done

    @property
    def last_device(self) -> str | None:
        return self.routes[-1].device if self.routes else None

    @property
    def last_devices(self) -> tuple[str, ...]:
        """The devices of the last two pages, so a run can be seen and broken."""
        return tuple(route.device for route in self.routes[-2:])

    @property
    def roles(self) -> tuple[str, ...]:
        """The roles of the pages planned so far, in order."""
        return tuple(route.page.role for route in self.routes if route.page.role)


@dataclass(frozen=True, slots=True)
class Plan:
    """A whole edition, planned as one sequence of pages."""

    routes: tuple[Route, ...]
    cost: int
    waste: int
    fallbacks: tuple[dict[str, Any], ...] = ()

    @property
    def pages(self) -> tuple[PagePlan, ...]:
        return tuple(route.page_plan for route in self.routes)

    @property
    def first_device(self) -> str | None:
        return self.routes[0].device if self.routes else None

    @property
    def last_device(self) -> str | None:
        return self.routes[-1].device if self.routes else None

    @property
    def last_devices(self) -> tuple[str, ...]:
        """The devices of the last two pages, so a run can be seen and broken."""
        return tuple(route.device for route in self.routes[-2:])

    @property
    def roles(self) -> tuple[str, ...]:
        """The roles of the pages planned so far, in order."""
        return tuple(route.page.role for route in self.routes if route.page.role)


def _key(node: _Node) -> tuple:
    """Two states that must print the same material the same way are one."""
    return (
        node.queue.section,
        tuple((part.item_id, part.start, part.part, part.section) for part in node.queue.stories),
        tuple((item.id, index) for item, index in node.queue.briefs),
        node.last_device,
    )


def _route(
    m: Measure,
    state: PageState,
    draft: Draft,
    labels: tuple[Label, ...],
    *,
    chosen_role: roles.Chosen | None = None,
) -> Route:
    page = rules.facts(m, state, draft)
    merged = tuple(draft.labels) if draft.labels else labels
    reason = chosen_role.reason if chosen_role else None
    if reason is None and draft.reason is not None:
        reason = draft.reason
    short = page.get("short")
    if reason is None and short is not None:
        # The page ends short because its material is spent, not because the
        # composer failed. The reason travels with the page so the wall can say why.
        reason = {
            "kind": "page",
            "code": "short-for-material",
            "params": {"free": short, "capacity": page["capacity"], "page": state.number},
        }
    return Route(
        page=PagePlan(
            number=state.number,
            section=state.section,
            device=draft.device,
            regions=draft.regions,
            labels=merged,
            role=chosen_role.role if chosen_role else "",
            role_reason=reason,
        ),
        used=page["used"],
        capacity=page["capacity"],
        items=page["items"],
        briefs=page["briefs"],
        device=draft.device,
        reason=draft.reason,
        labels=merged,
    )


def _opening(
    m: Measure,
    rest: Queue,
    draft: Draft,
    *,
    number: int,
    weights: rules.Weights,
    policy: Any,
) -> tuple[tuple[Any, ...], tuple[Label, ...], int, tuple[Pending, ...], tuple[Item, ...]] | None:
    """Open the next department at the foot of this page, if the room is there.

    Returns the tail's regions, the label it prints, the material it took, and the
    department that is now current. `None` means the next department opens on its
    own sheet, which is the ordinary case.
    """
    if not policy.share_sheets or number == 1:
        return None
    queue = rest
    # Only a page that has finished its department can hand its foot to the next.
    if any(part.section == queue.section for part in queue.stories):
        return None
    if any(index == queue.section for _, index in queue.briefs):
        return None
    following = queue.skip_empty()
    if following.section >= len(queue.names) or following.section == queue.section:
        return None
    capacity = m.capacity_for(number)
    row = draft.used
    if capacity - row < policy.min_tail:
        return None
    stories, briefs = following.of_section(following.section)
    state = PageState(
        number=number,
        section=following.section_name(following.section),
        stories=stories,
        briefs=briefs,
        first=False,
    )
    tail = department_tail(m, state, row=row, limit=capacity)
    if tail is None:
        return None
    label = Label(section=state.section, row=row, rows=BAND_ROWS)
    return (tail.regions, (label,), following.section, tail.stories, tail.briefs)


def _expand(
    m: Measure,
    node: _Node,
    *,
    number: int,
    weights: rules.Weights,
    policy: Any,
    strict: bool = True,
) -> Iterable[_Node]:
    queue = node.queue
    section = queue.section
    stories, briefs = queue.of_section(section)
    if not stories and not briefs:
        # Nothing left in this department: the next page belongs to the next one.
        yield _Node(
            queue.skip_empty(),
            node.routes,
            node.cost,
            node.waste,
            node.fallbacks,
        )
        return
    state = PageState(
        number=number,
        section=queue.section_name(section),
        stories=stories,
        briefs=briefs,
        first=number == 1,
    )
    degraded_only = False
    drafts = rules.drafted(m, state)
    if not drafts:
        # The look named no device that can print this kind. Widen to the kind's
        # own devices before giving the page to the last resort, and say so.
        widened = rules.drafted(m, state, ignore_look=True)
        if widened:
            drafts = [_narrowed(draft, m, state, number) for draft in widened]
    # The same page without its events: an event is an editorial choice, so the
    # search must see what the page looks like if it keeps its copy instead.
    m.without_events()
    quiet = rules.drafted(m, state)
    m.with_events()
    if not drafts:
        from .devices import any_page

        degraded = any_page(m, state)
        if degraded is None:
            return
        drafts = [_with_reason(degraded, m, state, number)]
        quiet = []
        degraded_only = True

    seen_pages: set[tuple] = set()
    for draft in [*drafts, *quiet]:
        # Briefs close the foot a page leaves short, so the graph of devices does
        # not have to reach every remaining height.
        draft = close_foot(m, state, draft)
        draft = _one_event(m, state, draft)
        rest = queue.with_page(section, draft.stories, draft.briefs)
        why = None if degraded_only else rules.valid(m, state, draft)
        # A short page is allowed at the end of the edition, not at the end of a
        # department that another department follows: that is the wasted sheet the
        # owner objected to. There, only an opening can justify the short page.
        more_after = any(part.section > rest.section for part in rest.stories) or any(
            index > rest.section for _, index in rest.briefs
        )
        short_only = why == "ends far short with material remaining"
        if short_only and more_after:
            why = "ends a department short with material following"
        # A department may also finish early and hand a blank half-sheet to the
        # next one. That is the same waste: the room must be opened, or the page is
        # not planned.
        gap = m.capacity_for(number) - draft.used
        blank_then_next = strict and more_after and gap > ROOM_FOR_NEXT
        # A page that ends its department early is only a failure if nothing else
        # can use the room. The next department may, so the page is judged again
        # with that opening printed on it.
        opening = _opening(m, rest, draft, number=number, weights=weights, policy=policy)
        candidates: list[tuple[Draft, Queue, tuple[Label, ...]]] = []
        if why is None:
            candidates.append((draft, rest, ()))
        if opening is not None:
            regions, labels, following, tail_stories, tail_briefs = opening
            merged = Draft(
                device=draft.device,
                regions=(*draft.regions, *regions),
                stories=tail_stories,
                briefs=tuple(tail_briefs),
            )
            # The departments after the opening keep their material untouched; the
            # department that opened keeps only what the tail did not print, so no
            # part is ever queued twice.
            opened = Queue(
                rest.names,
                (
                    *tail_stories,
                    *(part for part in rest.stories if part.section > following),
                ),
                _without(rest, following, tail_briefs),
                following,
            ).skip_empty()
            merged_why = None if degraded_only else rules.valid(m, state, merged)
            if merged_why is None:
                candidates.append((merged, opened, labels))
        for chosen, after, labels in candidates:
            if blank_then_next and not labels:
                continue
            printed = rules.facts(m, state, chosen)
            earned = roles.choose(
                m,
                state,
                chosen,
                roles=node.roles,
                material_after=_blocks_left(after),
                kinds_after=_kinds_left(m, after),
                previous_devices=node.last_devices,
            )
            value = rules.score(printed, chosen.device, node.last_device, weights)
            # A run of pages that all do the same job is the monotony the editorial
            # review named. The composer, not the judge, is what should avoid it, so
            # a page that earns a different role is worth more than one that does not.
            previous_role = node.roles[-1] if node.roles else ""
            if previous_role and earned.role == previous_role:
                value -= weights.role_repeat
            elif previous_role:
                value += weights.role_change
            if any(
                region.drop_cap or region.pull_quote or region.figure for region in chosen.regions
            ):
                value += weights.event
            if chosen.reason and chosen.reason.get("code") == "look-too-narrow":
                # The look named nothing that could print this kind. The page is
                # offered rather than imposed: any valid page from the look's own
                # whitelist outranks it.
                value -= weights.look_narrow
            fingerprint = (
                chosen.device,
                tuple((r.slot, r.part.item_id, r.part.start, r.part.end) for r in chosen.regions),
            )
            if fingerprint in seen_pages:
                continue
            seen_pages.add(fingerprint)
            route = _route(m, state, chosen, labels, chosen_role=earned)
            yield _Node(
                after,
                (*node.routes, route),
                node.cost - value + weights.page,
                node.waste + max(0, printed["capacity"] - printed["used"]),
                ((*node.fallbacks, chosen.reason) if chosen.reason is not None else node.fallbacks),
            )


def _blocks_left(queue: Queue) -> int:
    """Blocks still queued, so a role knows whether the edition is ending."""
    return sum(1 for _ in queue.stories) + len(queue.briefs)


def _kinds_left(m: Measure, queue: Queue) -> frozenset[str]:
    from . import kinds

    return frozenset(kinds.of(m.scenario.item(part.item_id)).name for part in queue.stories)


def _without(queue: Queue, section: int, left: tuple[Item, ...]) -> tuple:
    """The queue's briefs once the opening printed some of them.

    `left` is what the opening did not print, so the section's briefs that are no
    longer in it are the ones the opening used.
    """
    kept = {item.id for item in left}
    return tuple(
        (item, index)
        for item, index in queue.briefs
        if not (index == section and item.id not in kept)
    )


def _emergency(
    m: Measure,
    node: _Node,
    *,
    number: int,
    weights: rules.Weights,
    policy: Any,
) -> _Node | None:
    """A page printed by the last resort, when no shape in the catalogue fits."""
    from .devices import last_resort

    queue = node.queue
    section = queue.section
    stories, briefs = queue.of_section(section)
    if not stories and not briefs:
        return None
    state = PageState(
        number=number,
        section=queue.section_name(section),
        stories=stories,
        briefs=briefs,
        first=number == 1,
    )
    draft = last_resort(m, state)
    if draft is None:
        return None
    rest = queue.with_page(section, draft.stories, draft.briefs)
    printed = rules.facts(m, state, draft)
    earned = roles.choose(
        m,
        state,
        draft,
        roles=node.roles,
        material_after=_blocks_left(rest),
        kinds_after=_kinds_left(m, rest),
        previous_devices=node.last_devices,
    )
    route = _route(m, state, draft, (), chosen_role=earned)
    return _Node(
        rest.skip_empty(),
        (*node.routes, route),
        node.cost - printed["used"] + weights.page,
        node.waste + max(0, printed["capacity"] - printed["used"]),
        (*node.fallbacks, draft.reason) if draft.reason else node.fallbacks,
    )


def _one_event(m: Measure, state: PageState, draft: Draft) -> Draft:
    """A page carries one event: the first region that took one keeps it.

    Each device decides its own events, and a page assembled from several regions
    can take a pull quote twice — the browser caught page 6 of a plan carrying two.
    An event is the page's loudest thing, so a second one competes with the first
    and with the argument the page is making. The later region loses its quote and
    is re-charged without it: a region that keeps the rows an event no longer needs
    holds air the plan calls printed.
    """
    if sum(1 for region in draft.regions if region.pull_quote) <= 1:
        return draft
    kept = False
    regions: list[Region] = []
    for region in draft.regions:
        if not region.pull_quote or not kept:
            kept = kept or bool(region.pull_quote)
            regions.append(region)
            continue
        item = m.scenario.item(region.part.item_id)
        plate = region.role == "plate"
        rows = m.height(
            item,
            region.span,
            region.role,
            region.part.start,
            region.part.end,
            plate=plate,
            step=None if plate else region.type_role,
            event_rows=0,
        )
        regions.append(replace(region, pull_quote=None, rows=rows))
    return replace(draft, regions=tuple(regions))


def _narrowed(draft: Draft, m: Measure, state: PageState, number: int) -> Draft:
    """Name the look that left a kind with no device of its own."""
    from . import kinds

    kind = kinds.of(m.scenario.item(state.stories[0].item_id)).name if state.stories else "briefs"
    return Draft(
        device=draft.device,
        regions=draft.regions,
        stories=draft.stories,
        briefs=draft.briefs,
        labels=draft.labels,
        reason=terms.reason(
            terms.KIND_LOOK,
            terms.CODE_LOOK_TOO_NARROW,
            look=m.look.name,
            kind=kind,
            device=draft.device,
            page=number,
        ),
    )


def _with_reason(draft: Draft, m: Measure, state: PageState, number: int) -> Draft:
    """Name the kind that had no curated device."""
    from . import kinds

    kind = kinds.of(m.scenario.item(state.stories[0].item_id)).name if state.stories else "briefs"
    return Draft(
        device=draft.device,
        regions=draft.regions,
        stories=draft.stories,
        briefs=draft.briefs,
        reason=terms.reason(
            terms.KIND_PLANNER,
            terms.CODE_NO_DEVICE_FOR_KIND,
            kind=kind,
            page=number,
        ),
    )


def plan_edition(
    m: Measure,
    queue: Queue,
    *,
    weights: rules.Weights,
    policy: Any,
    beam: int = BEAM,
    keep: int = 1,
) -> tuple[Plan, ...]:
    """The best page sequences for the whole edition, cheapest first."""
    live = [_Node(queue.skip_empty())]
    finished: list[_Node] = []
    seen: set[tuple] = set()
    number = 1
    while live and number <= 60:
        expanded: list[_Node] = []
        for node in live:
            if node.done:
                finished.append(node)
                continue
            children = list(_expand(m, node, number=number, weights=weights, policy=policy))
            if not children:
                emergency = _emergency(m, node, number=number, weights=weights, policy=policy)
                if emergency is not None:
                    children = [emergency]
            if not children:
                # No curated page can print this material without opening the next
                # department. The edition still prints: the rule loosens rather than
                # the paper stopping.
                children = list(
                    _expand(
                        m,
                        node,
                        number=number,
                        weights=weights,
                        policy=policy,
                        strict=False,
                    )
                )
            for child in children:
                if child.done:
                    finished.append(child)
                    continue
                key = _key(child)
                if key in seen:
                    continue
                seen.add(key)
                expanded.append(child)
        if not finished and not expanded:
            break
        expanded.sort(key=lambda node: node.cost)
        live = expanded[:beam]
        number += 1
    finished.sort(key=lambda node: (len(node.fallbacks), node.cost))
    return tuple(
        Plan(
            routes=tuple(
                replace(route, page=replace(route.page, number=index + 1))
                for index, route in enumerate(node.routes)
            ),
            cost=node.cost,
            waste=node.waste,
            fallbacks=node.fallbacks,
        )
        for node in finished[:keep]
    )


__all__ = ["BEAM", "TAIL_DEVICE", "Plan", "Queue", "Route", "plan_edition"]
