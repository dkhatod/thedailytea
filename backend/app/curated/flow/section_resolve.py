"""Resolve a procedural section request into ordered atomic source blocks.

Eligibility and block selection are capability-based: an offer's open material `kind`
is never branched on; the pack contract maps declared capability tags to engine block
procedures. A capability a pack/plugin no longer supplies is excluded or refused with a
structured reason, and required capabilities must still be declared by assigned material.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, cast
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.curated.contracts.common import Reason
from app.curated.contracts.picture_facts import of
from app.curated.contracts.procedural_section import (
    SectionContract,
    SectionInput,
    SectionOffer,
    reason,
)

from .section_result import Resolution

SUPPORTED_REQUIRE = {
    "source.featured",
    "source_present",
    "capabilities_allowed",
    "palette_from",
    "start_times_sole_presentation",
    "ordered_rows_as_card",
}


def _aware(raw: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None


def _picture_problem(offer: SectionOffer, *, caption: bool = False) -> list[Reason]:
    facts = offer.facts
    picture = offer.picture
    problems: list[Reason] = []
    if picture is None:
        return [reason("image_missing", "source", source=offer.id)]
    if of(picture).affordance.refusal is not None:
        problems.append(
            reason(
                "image_unavailable",
                "source",
                source=offer.id,
                cause=str(of(picture).affordance.refusal),
            )
        )
    elif not (picture.url or "").strip():
        problems.append(reason("image_missing", "source", source=offer.id))
    credit = facts.credit or picture.credit or ""
    if not credit.strip():
        problems.append(reason("credit_missing", "source", source=offer.id))
    if caption:
        words = facts.caption or picture.caption or ""
        if not words.strip():
            problems.append(reason("caption_missing", "source", source=offer.id))
    return problems


def _event_problems(offer: SectionOffer, *, require_at: bool, zone_required: bool) -> list[Reason]:
    facts = offer.facts
    problems: list[Reason] = []
    if zone_required:
        if not facts.zone:
            problems.append(reason("facts_missing", "source", source=offer.id, field="facts.zone"))
        else:
            try:
                ZoneInfo(facts.zone)
            except ZoneInfoNotFoundError:
                problems.append(reason("zone_invalid", "source", source=offer.id, zone=facts.zone))
    for event in facts.events:
        at = _aware(event.at) if event.at else None
        if not event.id or not event.label or (require_at and at is None):
            problems.append(
                reason(
                    "event_invalid",
                    "source",
                    source=offer.id,
                    event=event.id or "unidentified",
                    need="id, label, aware at",
                )
            )
            continue
        if event.at and at is None:
            problems.append(
                reason(
                    "event_invalid",
                    "source",
                    source=offer.id,
                    event=event.id,
                    need="aware at",
                )
            )
            continue
        if event.end:
            end = _aware(event.end)
            if end is None or (at is not None and end <= at):
                problems.append(
                    reason(
                        "event_invalid",
                        "source",
                        source=offer.id,
                        event=event.id,
                        need="aware end after at",
                    )
                )
    return problems


def _form_problems(offer: SectionOffer, form: str) -> list[Reason]:
    facts = offer.facts
    problems: list[Reason] = []
    if form == "ordered_rows":
        if not (facts.title or "").strip():
            problems.append(reason("facts_missing", "source", source=offer.id, field="facts.title"))
        if not facts.rows and not facts.events:
            problems.append(reason("facts_missing", "source", source=offer.id, field="facts.rows"))
        elif not facts.rows_complete:
            problems.append(
                reason(
                    "rows_not_complete",
                    "source",
                    source=offer.id,
                    rows=len(facts.rows) or len(facts.events),
                )
            )
        if facts.events:
            problems.extend(_event_problems(offer, require_at=True, zone_required=True))
        if offer.picture is not None:
            problems.extend(_picture_problem(offer))
    elif form == "prose":
        if not (facts.title or "").strip():
            problems.append(reason("facts_missing", "source", source=offer.id, field="facts.title"))
        if not (facts.byline or "").strip():
            problems.append(
                reason("facts_missing", "source", source=offer.id, field="facts.byline")
            )
        if not any(part.strip() for part in facts.body):
            problems.append(reason("facts_missing", "source", source=offer.id, field="facts.body"))
    elif form == "picture":
        problems.extend(_picture_problem(offer, caption=True))
    elif form == "start_times":
        if not facts.events:
            problems.append(
                reason("facts_missing", "source", source=offer.id, field="facts.events")
            )
        problems.extend(_event_problems(offer, require_at=False, zone_required=True))
    return problems


def _select_block(
    contract: SectionContract, offer: SectionOffer, allowed: tuple[str, ...] | None
) -> tuple[str | None, str | None, str | None, str]:
    mapped = [
        (capability, contract.capability_blocks[capability])
        for capability in offer.capabilities
        if capability in contract.capability_blocks
    ]
    if allowed is not None:
        filtered = [(cap, form) for cap, form in mapped if cap in allowed]
        if filtered:
            return filtered[0][0], filtered[0][1], None, ""
        if mapped:
            return None, None, "not_allowed", mapped[0][0]
    elif mapped:
        return mapped[0][0], mapped[0][1], None, ""
    first = offer.capabilities[0] if offer.capabilities else "none"
    return None, None, "unsupported", first


def _has_picture(offer: SectionOffer) -> bool:
    return (
        offer.picture is not None
        and of(offer.picture).affordance.refusal is None
        and bool((offer.picture.url or "").strip())
    )


def _score(contract: SectionContract, capability: str | None) -> int:
    return contract.capability_scores.get(capability or "", 0)


def _refused(reasons: list[Reason], **fields: object) -> Resolution:
    return Resolution(status="refused", reasons=tuple(reasons), **cast(Any, fields))


def resolve_section(contract: SectionContract, input_: SectionInput) -> Resolution:
    """Resolve the request into ordered atomic blocks, or refuse with structured reasons."""
    reasons: list[Reason] = []
    constraints = input_.constraints
    allowed = constraints.allowed_capabilities
    reasons.append(
        reason(
            "mode_selected",
            "section",
            mode=input_.mode,
            section_id=input_.id,
            name=input_.name,
            capabilities=len(allowed) if allowed is not None else 0,
        )
    )
    for requirement in constraints.require:
        if requirement.code not in SUPPORTED_REQUIRE:
            return _refused([reason("unknown_code", "constraint", code=requirement.code)])
    for obligation in (*contract.obligations, *constraints.obligations):
        if obligation.code in ("together", "subordinate") and obligation.max_gap_px is None:
            return _refused(
                [
                    reason(
                        "obligation_invalid",
                        "constraint",
                        code=obligation.code,
                        a=obligation.a,
                        b=obligation.b,
                    )
                ]
            )
        if obligation.code in ("before", "together", "subordinate", "protected") and (
            not obligation.a or not obligation.b
        ):
            return _refused(
                [
                    reason(
                        "obligation_invalid",
                        "constraint",
                        code=obligation.code,
                        a=obligation.a or "-",
                        b=obligation.b or "-",
                    )
                ]
            )
    forbidden = set(constraints.forbidden)
    offers = {offer.id: offer for offer in input_.sources}
    eligible: dict[str, SectionOffer] = {}
    forms: dict[str, str] = {}
    capabilities: dict[str, str] = {}
    excluded_ids: list[str] = []
    for offer_id, offer in offers.items():
        if offer_id in forbidden:
            problem = [reason("source_forbidden", "section", source=offer_id)]
        else:
            capability, form, failure, detail = _select_block(contract, offer, allowed)
            if failure == "not_allowed":
                problem = [
                    reason(
                        "capability_not_allowed",
                        "section",
                        source=offer_id,
                        capability=detail,
                    )
                ]
            elif failure == "unsupported" or capability is None or form is None:
                problem = [
                    reason(
                        "capability_unsupported",
                        "section",
                        source=offer_id,
                        kind=offer.kind,
                        capability=detail,
                    )
                ]
            else:
                problem = _form_problems(offer, form)
                if not problem:
                    capabilities[offer_id] = capability
                    forms[offer_id] = form
        if problem:
            excluded_ids.append(offer_id)
            reasons.extend(problem)
            continue
        eligible[offer_id] = offer
    if input_.mode == "arranged":
        assignments = list(constraints.assignments)
        if not assignments:
            assignments = [
                offer_id
                for offer_id, _offer in sorted(
                    eligible.items(), key=lambda pair: (pair[1].priority, pair[0])
                )
            ]
        seen_assignments: set[str] = set()
        for offer_id in assignments:
            if offer_id in seen_assignments:
                return _refused(
                    [*reasons, reason("assignment_duplicate", "constraint", source=offer_id)]
                )
            seen_assignments.add(offer_id)
            if offer_id not in offers:
                return _refused(
                    [*reasons, reason("assignment_unknown", "constraint", source=offer_id)]
                )
        assigned_ids = [offer_id for offer_id in assignments if offer_id in eligible]
        reasons.append(
            reason(
                "assignments_explicit",
                "section",
                mode="arranged",
                assigned=len(assigned_ids),
                excluded=len(excluded_ids),
            )
        )
    else:
        order_rank = {name: index for index, name in enumerate(contract.reading_order)}
        assigned_ids = [
            offer_id
            for offer_id, _offer in sorted(
                eligible.items(),
                key=lambda pair: (
                    order_rank.get(capabilities[pair[0]], len(order_rank)),
                    pair[1].priority,
                    pair[0],
                ),
            )
        ]
        reasons.append(
            reason(
                "assignments_derived",
                "section",
                mode="derived",
                assigned=len(assigned_ids),
                excluded=len(excluded_ids),
            )
        )
    if not assigned_ids:
        return _refused(
            [
                *reasons,
                reason(
                    "empty_section",
                    "section",
                    fix="supply at least one eligible material offer",
                ),
            ],
            excluded=tuple(excluded_ids),
        )
    assigned = [eligible[offer_id] for offer_id in assigned_ids]
    for capability in constraints.required_capabilities:
        if not any(capability in offer.capabilities for offer in assigned):
            return _refused(
                [*reasons, reason("capability_missing", "section", capability=capability)],
                excluded=tuple(excluded_ids),
            )
    for offer in assigned:
        reasons.append(
            reason(
                "capability_selected",
                "section",
                source=offer.id,
                capability=capabilities[offer.id],
                form=forms[offer.id],
            )
        )
    featured: SectionOffer
    if input_.mode == "arranged":
        requested = constraints.featured_source
        if requested:
            if requested not in offers:
                return _refused(
                    [*reasons, reason("featured_unknown", "constraint", source=requested)],
                    excluded=tuple(excluded_ids),
                )
            if requested not in assigned_ids:
                return _refused(
                    [
                        *reasons,
                        reason(
                            "featured_not_assigned",
                            "constraint",
                            source=requested,
                            fix="add source to assignments and allowed capabilities",
                        ),
                    ],
                    excluded=tuple(excluded_ids),
                )
            featured = eligible[requested]
            reasons.append(
                reason("featured_source_satisfied", "constraint", source=requested, mode="arranged")
            )
        else:
            featured = min(
                assigned,
                key=lambda o: (-_score(contract, capabilities[o.id]), o.priority, o.id),
            )
            reasons.append(
                reason(
                    "feature_default_assigned",
                    "section",
                    featured_source=featured.id,
                    capability=capabilities[featured.id],
                    kind=featured.kind,
                    score=_score(contract, capabilities[featured.id]),
                )
            )
    else:
        featured = min(
            assigned,
            key=lambda o: (-_score(contract, capabilities[o.id]), o.priority, o.id),
        )
        reasons.append(
            reason(
                "feature_derived",
                "section",
                featured_source=featured.id,
                capability=capabilities[featured.id],
                kind=featured.kind,
                score=_score(contract, capabilities[featured.id]),
                candidates=len(assigned),
                rule="capability score then priority then stable id",
            )
        )
    hero: SectionOffer | None = None
    hero_rule = ""
    if _has_picture(featured):
        hero = featured
        hero_rule = "featured_image"
    else:
        pictured = [o for o in assigned if _has_picture(o)]
        if pictured:
            hero = pictured[0]
            hero_rule = "supporting_image_for_feature_without_image"
    if hero is not None:
        reasons.append(
            reason(
                "hero_image_selected",
                "layout",
                source=hero.id,
                rule=hero_rule,
                asset=hero.picture.url if hero.picture and hero.picture.url else "unidentified",
            )
        )
    else:
        reasons.append(reason("no_image_available", "layout", note="text-first fallback"))
    palette_source: SectionOffer | None
    palette_rule: str
    requested_palette = constraints.palette_from
    if requested_palette == "featured_image":
        palette_source = hero
        palette_rule = "featured_image"
    elif isinstance(requested_palette, str) and requested_palette:
        if (
            requested_palette in eligible
            and requested_palette in assigned_ids
            and _has_picture(eligible[requested_palette])
        ):
            palette_source = eligible[requested_palette]
            palette_rule = "explicit_source"
        else:
            palette_source = None
            palette_rule = "explicit_source"
            reasons.append(
                reason(
                    "source_unavailable",
                    "palette",
                    requested=requested_palette,
                    fix="assign an image source or use featured_image",
                )
            )
    else:
        palette_source = hero
        palette_rule = "hero_image" if hero is not None else "none"
    optional: list[str] = []
    for offer_id in constraints.optional:
        if offer_id not in offers:
            return _refused(
                [
                    *reasons,
                    reason("optional_unknown", "constraint", source=offer_id),
                ],
                excluded=tuple(excluded_ids),
            )
        if offer_id in assigned_ids:
            optional.append(offer_id)
    protected_optional = {featured.id}
    if hero is not None:
        protected_optional.add(hero.id)
    for requirement in constraints.require:
        if requirement.source:
            protected_optional.add(requirement.source)
    protected_hit = next((sid for sid in optional if sid in protected_optional), None)
    if protected_hit is not None:
        return _refused(
            [
                *reasons,
                reason("optional_protected", "constraint", source=protected_hit),
            ],
            excluded=tuple(excluded_ids),
        )
    if input_.reading_order:
        seen_order: set[str] = set()
        for offer_id in input_.reading_order:
            if offer_id in seen_order:
                return _refused(
                    [
                        *reasons,
                        reason("reading_order_duplicate", "constraint", source=offer_id),
                    ],
                    excluded=tuple(excluded_ids),
                )
            seen_order.add(offer_id)
            if offer_id not in assigned_ids:
                return _refused(
                    [
                        *reasons,
                        reason("reading_order_unknown", "constraint", source=offer_id),
                    ],
                    excluded=tuple(excluded_ids),
                )
        missing = [offer_id for offer_id in assigned_ids if offer_id not in seen_order]
        if missing:
            return _refused(
                [
                    *reasons,
                    reason(
                        "reading_order_incomplete",
                        "constraint",
                        source=missing[0],
                        missing=len(missing),
                    ),
                ],
                excluded=tuple(excluded_ids),
            )
        ordered = [eligible[offer_id] for offer_id in input_.reading_order]
    else:
        ordered = assigned
    for requirement in constraints.require:
        code = requirement.code
        source = requirement.source
        ok = True
        if code == "source.featured":
            ok = featured.id == source
        elif code == "source_present":
            ok = source in assigned_ids
        elif code == "capabilities_allowed":
            ok = allowed is None or all(capabilities[offer.id] in allowed for offer in assigned)
        elif code == "palette_from":
            ok = (
                palette_source is not None and palette_source.id == source
                if source
                else palette_source is not None
            )
        elif code == "start_times_sole_presentation":
            ok = (
                source in assigned_ids and forms.get(source) == "start_times"
                if source
                else any(forms[offer.id] == "start_times" for offer in assigned)
            )
        elif code == "ordered_rows_as_card":
            ok = (
                source in assigned_ids
                and forms.get(source) == "ordered_rows"
                and source != featured.id
                and (hero is None or source != hero.id)
                if source
                else any(
                    forms[offer.id] == "ordered_rows"
                    and offer.id != featured.id
                    and (hero is None or offer.id != hero.id)
                    for offer in assigned
                )
            )
        if not ok:
            return _refused(
                [
                    *reasons,
                    reason(
                        "require_unsatisfied",
                        "constraint",
                        code=code,
                        source=source or "-",
                        featured=featured.id,
                    ),
                ],
                excluded=tuple(excluded_ids),
            )
    return Resolution(
        status="ok",
        reasons=tuple(reasons),
        ordered=tuple(ordered),
        featured=featured,
        hero=hero,
        palette_source=palette_source,
        palette_rule=palette_rule,
        optional=tuple(optional),
        excluded=tuple(excluded_ids),
        obligations=(*contract.obligations, *constraints.obligations),
        forms=forms,
        capabilities=capabilities,
    )


__all__ = ["resolve_section"]
