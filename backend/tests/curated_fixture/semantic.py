"""Observed homes, references and contract-derived checks for composed page plans."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from app.curated.contracts.common import CuratedModel, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Style
from app.curated.critic.geometry import measured_slack
from app.curated.critic.printed_policy import printed
from app.curated.critic.rules.space import SLACK_RECORD_TOLERANCE_PX

HEADING_ROLES = frozenset({"masthead", "title", "heading"})
HomeKind = Literal["body", "band", "more"]
ReferenceKind = Literal["refs", "page_ref", "open"]
TargetKind = Literal["item", "page"]


@dataclass(frozen=True)
class Home:
    """One observed printed occurrence of an item on a page."""

    item_id: str
    version_id: str | None
    kind: HomeKind
    primary: bool
    page: str
    page_n: int
    desk: str
    section: str
    print_class: str
    label: str


@dataclass(frozen=True)
class Reference:
    """One observed reference: a printed page map entry, a page pointer or an open control."""

    kind: ReferenceKind
    source_page: str
    source_page_n: int
    target_item: str | None
    target_version_id: str | None
    target_page: str | None
    target_page_n: int | None
    open_target: str | None
    page_ref: int | None
    label: str
    url: str | None


@dataclass(frozen=True)
class Target:
    """One observed pressable control with its opening and ultimate target kept separate."""

    item_id: str | None
    version_id: str | None
    opening_target: str | None
    opening_kind: TargetKind | None
    page_ref: int | None
    target_page: str | None
    target_page_n: int | None
    url: str | None
    source_item_id: str | None
    source_version_id: str | None
    source_page: str
    source_page_n: int
    label: str


@dataclass(frozen=True)
class Decorative:
    """An item id carried by a primitive that is not a home or a pressable reference."""

    item_id: str
    version_id: str | None
    page: str
    page_n: int
    group: str
    primitive_type: str


@dataclass(frozen=True)
class Observation:
    """Everything observed on one composed frame, kept by item identity."""

    homes: tuple[Home, ...]
    references: tuple[Reference, ...]
    targets: tuple[Target, ...]
    decorative: tuple[Decorative, ...]


@dataclass(frozen=True)
class SlackMismatch:
    """One page whose recorded slack disagrees with its measured content."""

    page: str
    page_n: int
    recorded_px: int
    measured_px: int

    def __str__(self) -> str:
        return (
            f"{self.page} (p{self.page_n}): recorded {self.recorded_px}px "
            f"measured {self.measured_px}px"
        )


def page_identities(plan: PagePlan) -> dict[str, Page]:
    """Every page keyed by its desk or role and its ordinal, never by page number.

    An inserted page within one desk renumbers that desk's later pages, so identities survive
    shifts outside a desk, not intra-desk insertion.
    """
    out: dict[str, Page] = {}
    seen: dict[str, int] = {}
    for page in plan.pages:
        base = page.desk or str(page.role)
        seen[base] = seen.get(base, 0) + 1
        out[f"{base}#{seen[base]}"] = page
    return out


def page_identity_by_number(plan: PagePlan) -> dict[int, str]:
    """Map each printed page number to its desk#ordinal identity."""
    return {page.n: identity for identity, page in page_identities(plan).items()}


def pages_of_desk(plan: PagePlan, desk: str) -> tuple[Page, ...]:
    """The pages one desk prints, in print order."""
    return tuple(page for page in plan.pages if page.desk == desk)


def _version_id(
    item_id: str | None,
    facts: Mapping[str, ItemFacts] | None,
    plan: PagePlan | None = None,
) -> str | None:
    if not item_id:
        return None
    if facts is not None and item_id in facts:
        return facts[item_id].version_id
    if plan is not None and item_id in plan.printed_bodies:
        return plan.printed_bodies[item_id].item_version_id
    return None


def _label_for(
    item_id: str,
    facts: Mapping[str, ItemFacts] | None,
    page: Page | None = None,
) -> str:
    if facts is not None and item_id in facts:
        return facts[item_id].title
    if page is not None:
        for primitive in page.primitives:
            if primitive.item_id == item_id and primitive.lines:
                return " ".join(line.text for line in primitive.lines)
    return ""


def _primitive_label(primitive: Primitive) -> str:
    if primitive.lines:
        return " ".join(line.text for line in primitive.lines)
    return primitive.alt or ""


def _kind(print_class: str, page: Page) -> HomeKind:
    if print_class == "band":
        return "band"
    if page.section == "more" or str(page.role) == "more":
        return "more"
    return "body"


def _page_printed(plan: PagePlan, page: Page) -> dict[str, Any]:
    return printed(plan.model_copy(update={"pages": [page]}))


def _homes_for(
    plan: PagePlan,
    facts: Mapping[str, ItemFacts] | None,
    canonical_pages: Mapping[str, int],
) -> tuple[Home, ...]:
    found: list[Home] = []
    for identity, page in page_identities(plan).items():
        per_page = _page_printed(plan, page)
        for item_id in sorted(per_page):
            mark = per_page[item_id]
            for print_class in sorted(mark.groups):
                primary = (
                    page.n == canonical_pages.get(item_id, page.n)
                    if print_class == "features"
                    else True
                )
                found.append(
                    Home(
                        item_id=item_id,
                        version_id=_version_id(item_id, facts, plan),
                        kind=_kind(print_class, page),
                        primary=primary,
                        page=identity,
                        page_n=page.n,
                        desk=page.desk,
                        section=page.section,
                        print_class=print_class,
                        label=_label_for(item_id, facts, page),
                    )
                )
    return tuple(found)


def _opens(primitive: Primitive) -> str | None:
    if primitive.type != "text":
        return None
    if primitive.open_item_id is not None:
        return primitive.open_item_id
    if primitive.role in HEADING_ROLES:
        return primitive.item_id
    return None


def _references_for(
    plan: PagePlan,
    facts: Mapping[str, ItemFacts] | None,
) -> tuple[Reference, ...]:
    found: list[Reference] = []
    by_number = page_identity_by_number(plan)
    for identity, page in page_identities(plan).items():
        for item_id in sorted(page.refs):
            if item_id.startswith("_"):
                continue
            target_n = page.refs[item_id]
            target_page = by_number.get(target_n)
            found.append(
                Reference(
                    kind="refs",
                    source_page=identity,
                    source_page_n=page.n,
                    target_item=item_id,
                    target_version_id=_version_id(item_id, facts, plan),
                    target_page=target_page,
                    target_page_n=target_n,
                    open_target=None,
                    page_ref=target_n,
                    label=_label_for(item_id, facts, page),
                    url=facts[item_id].url if facts is not None and item_id in facts else None,
                )
            )
        for primitive in page.primitives:
            if primitive.type != "text":
                continue
            target_n = primitive.page_ref
            target_page = by_number.get(target_n) if target_n is not None else None
            if target_n is not None:
                found.append(
                    Reference(
                        kind="page_ref",
                        source_page=identity,
                        source_page_n=page.n,
                        target_item=primitive.item_id,
                        target_version_id=_version_id(primitive.item_id, facts, plan),
                        target_page=target_page,
                        target_page_n=target_n,
                        open_target=_opens(primitive),
                        page_ref=target_n,
                        label=_primitive_label(primitive),
                        url=None,
                    )
                )
            opens = _opens(primitive)
            if opens is not None:
                found.append(
                    Reference(
                        kind="open",
                        source_page=identity,
                        source_page_n=page.n,
                        target_item=opens,
                        target_version_id=_version_id(opens, facts, plan),
                        target_page=None,
                        target_page_n=None,
                        open_target=opens,
                        page_ref=target_n,
                        label=_primitive_label(primitive),
                        url=facts[opens].url if facts is not None and opens in facts else None,
                    )
                )
    return tuple(found)


def _targets_for(
    plan: PagePlan,
    facts: Mapping[str, ItemFacts] | None,
) -> tuple[Target, ...]:
    found: list[Target] = []
    by_number = page_identity_by_number(plan)
    for identity, page in page_identities(plan).items():
        for primitive in page.primitives:
            if primitive.type != "text":
                continue
            opens = _opens(primitive)
            target_n = primitive.page_ref
            target_page = by_number.get(target_n) if target_n is not None else None
            if opens is None and target_n is None:
                continue
            opening = opens if opens is not None else target_page
            opening_kind: TargetKind | None = "item" if opens is not None else "page"
            found.append(
                Target(
                    item_id=opens,
                    version_id=_version_id(opens, facts, plan),
                    opening_target=opening,
                    opening_kind=opening_kind,
                    page_ref=target_n,
                    target_page=target_page,
                    target_page_n=target_n,
                    url=facts[opens].url if facts is not None and opens in facts else None,
                    source_item_id=primitive.item_id,
                    source_version_id=_version_id(primitive.item_id, facts, plan),
                    source_page=identity,
                    source_page_n=page.n,
                    label=_primitive_label(primitive),
                )
            )
    return tuple(found)


def _decorative_for(
    plan: PagePlan,
    facts: Mapping[str, ItemFacts] | None,
) -> tuple[Decorative, ...]:
    found: list[Decorative] = []
    for identity, page in page_identities(plan).items():
        printed_ids = set(_page_printed(plan, page))
        for primitive in page.primitives:
            ids = [one for one in (primitive.item_id, primitive.picture_item_id) if one]
            if not ids:
                continue
            if primitive.type == "text" and (_opens(primitive) is not None or primitive.page_ref):
                continue
            for item_id in dict.fromkeys(ids):
                if item_id in printed_ids:
                    continue
                found.append(
                    Decorative(
                        item_id=item_id,
                        version_id=_version_id(item_id, facts, plan),
                        page=identity,
                        page_n=page.n,
                        group=str(primitive.group_id or ""),
                        primitive_type=primitive.type,
                    )
                )
    return tuple(found)


def observe(plan: PagePlan, facts: Mapping[str, ItemFacts] | None = None) -> Observation:
    """Extract observed homes, references, pressable targets and decorative ids."""
    canonical = {item: mark.page for item, mark in printed(plan).items()}
    return Observation(
        homes=_homes_for(plan, facts, canonical),
        references=_references_for(plan, facts),
        targets=_targets_for(plan, facts),
        decorative=_decorative_for(plan, facts),
    )


def observed_homes(
    plan: PagePlan, facts: Mapping[str, ItemFacts] | None = None
) -> tuple[Home, ...]:
    return observe(plan, facts).homes


def observation_opens(observation: Observation, page_identity: str) -> frozenset[str]:
    """The item ids a press on one page opens, in observed target order."""
    return frozenset(
        one.opening_target
        for one in observation.targets
        if one.source_page == page_identity
        and one.opening_kind == "item"
        and one.opening_target is not None
    )


def observed_references(
    plan: PagePlan, facts: Mapping[str, ItemFacts] | None = None
) -> tuple[Reference, ...]:
    return observe(plan, facts).references


def observed_targets(
    plan: PagePlan, facts: Mapping[str, ItemFacts] | None = None
) -> tuple[Target, ...]:
    return observe(plan, facts).targets


def observed_decorative(
    plan: PagePlan, facts: Mapping[str, ItemFacts] | None = None
) -> tuple[Decorative, ...]:
    return observe(plan, facts).decorative


def duplicate_primary_homes(observation: Observation) -> tuple[str, ...]:
    """Item ids with more than one primary home occurrence."""
    counts = Counter(one.item_id for one in observation.homes if one.primary)
    return tuple(sorted(item for item, count in counts.items() if count > 1))


def observed_scopes(observation: Observation) -> dict[str, frozenset[str]]:
    """Primary home kinds per item, with a band counted as a body destination."""
    found: dict[str, set[str]] = {}
    for home in observation.homes:
        if home.primary:
            scope = "body" if home.kind == "band" else home.kind
            found.setdefault(home.item_id, set()).add(scope)
    return {item: frozenset(scopes) for item, scopes in found.items()}


def reference_problems(
    plan: PagePlan, facts: Mapping[str, ItemFacts] | None = None
) -> tuple[str, ...]:
    """Contract mismatches between observed references and observed homes."""
    observed = observe(plan, facts)
    homes = {one.item_id: one for one in observed.homes if one.primary}
    problems: list[str] = []
    for reference in observed.references:
        if reference.kind == "refs":
            target = reference.target_item
            home = homes.get(target or "")
            if home is None:
                problems.append(f"refs {reference.source_page}: {target} has no home")
            elif reference.target_page != home.page:
                problems.append(
                    f"refs {reference.source_page}: {target} points at {reference.target_page}, "
                    f"home is {home.page}"
                )
        elif reference.kind == "page_ref" and reference.target_page is None:
            problems.append(
                f"page_ref {reference.source_page}: page {reference.page_ref} does not exist"
            )
        elif reference.kind == "open":
            target = reference.target_item
            home = homes.get(target or "")
            if home is None:
                problems.append(f"open {reference.source_page}: {target} is not printed")
    return tuple(problems)


def open_target_problems(plan: PagePlan) -> tuple[str, ...]:
    """Primitives whose press opens a different item than the one they belong to."""
    problems: list[str] = []
    for identity, page in page_identities(plan).items():
        for primitive in page.primitives:
            if primitive.type != "text":
                continue
            opens = primitive.open_item_id
            if opens is not None and primitive.item_id is not None and opens != primitive.item_id:
                problems.append(f"{identity}: primitive for {primitive.item_id} opens {opens}")
    return tuple(problems)


def slack_mismatches(
    plan: PagePlan,
    style: Style,
    *,
    tolerance: int = SLACK_RECORD_TOLERANCE_PX,
    air: bool = False,
    last: bool = False,
) -> tuple[SlackMismatch, ...]:
    """Pages whose recorded slack differs from the frame's measured content."""
    frame = next(one for one in style.frames if one.frame_id == plan.frame_id)
    last_n = plan.pages[-1].n
    found: list[SlackMismatch] = []
    for identity, page in page_identities(plan).items():
        if (page.air and not air) or (page.n == last_n and not last):
            continue
        measured = measured_slack(frame, page)
        if abs(page.slack_px - measured) > tolerance:
            found.append(
                SlackMismatch(
                    page=identity,
                    page_n=page.n,
                    recorded_px=page.slack_px,
                    measured_px=measured,
                )
            )
    return tuple(found)


def _collect_reasons(value: object, found: list[Reason]) -> None:
    if isinstance(value, Reason):
        found.append(value)
    elif isinstance(value, CuratedModel):
        for name in type(value).model_fields:
            _collect_reasons(getattr(value, name), found)
    elif isinstance(value, Mapping):
        for one in value.values():
            _collect_reasons(one, found)
    elif isinstance(value, (list, tuple)):
        for one in value:
            _collect_reasons(one, found)


def structured_reasons(document: EditorialPlan | PagePlan) -> tuple[Reason, ...]:
    """Every structured reason an editorial or page plan states, at any contract depth."""
    found: list[Reason] = []
    _collect_reasons(document, found)
    return tuple(found)


def reasons_matching(
    document: EditorialPlan | PagePlan,
    *,
    kind: str | None = None,
    code: str | None = None,
    params: Mapping[str, Any] | None = None,
) -> tuple[Reason, ...]:
    """Structured reasons matching any stated kind, code or params."""
    out: list[Reason] = []
    for reason in structured_reasons(document):
        if kind is not None and reason.kind != kind:
            continue
        if code is not None and reason.code != code:
            continue
        if params is not None and any(
            reason.params.get(key) != value for key, value in params.items()
        ):
            continue
        out.append(reason)
    return tuple(out)


def has_reason(
    document: EditorialPlan | PagePlan,
    *,
    kind: str | None = None,
    code: str | None = None,
    params: Mapping[str, Any] | None = None,
) -> bool:
    return bool(reasons_matching(document, kind=kind, code=code, params=params))


def reason_codes(document: EditorialPlan | PagePlan) -> tuple[str, ...]:
    return tuple(sorted({reason.code for reason in structured_reasons(document)}))
