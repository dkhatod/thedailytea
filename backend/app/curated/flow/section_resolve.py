"""Resolve a procedural section request into ordered atomic source blocks."""

from __future__ import annotations

from datetime import datetime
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

CAPABILITY_SCORE = {"release": 100, "article": 90, "image": 80, "events": 70}
SUPPORTED_REQUIRE = {
    "source.featured",
    "source_present",
    "kinds_allowed",
    "palette_from",
    "timeline_sole_presentation",
    "release_as_card",
}


def _aware(raw: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None and parsed.utcoffset() is not None else None


def _offer_problems(offer: SectionOffer) -> list[Reason]:
    facts = offer.facts
    problems: list[Reason] = []
    picture = offer.picture
    if offer.kind == "release":
        for field_name, value in (
            ("title", facts.title),
            ("artist", facts.artist),
            ("date", facts.date),
        ):
            if not value:
                problems.append(
                    reason("source", "facts_missing", source=offer.id, field=f"facts.{field_name}")
                )
        if not facts.tracks:
            problems.append(
                reason("source", "facts_missing", source=offer.id, field="facts.tracks")
            )
        if facts.tracks and not facts.tracklist_complete:
            problems.append(
                reason(
                    "source",
                    "tracklist_not_complete",
                    source=offer.id,
                    tracks=len(facts.tracks),
                )
            )
        if picture is None:
            problems.append(reason("source", "image_missing", source=offer.id))
        else:
            if of(picture).affordance.refusal is not None:
                problems.append(
                    reason(
                        "source",
                        "image_unavailable",
                        source=offer.id,
                        cause=str(of(picture).affordance.refusal),
                    )
                )
            elif not (picture.url or "").strip():
                problems.append(reason("source", "image_missing", source=offer.id))
            if not (picture.credit or facts.credit or "").strip():
                problems.append(reason("source", "credit_missing", source=offer.id))
    elif offer.kind == "article":
        if not (facts.title or "").strip():
            problems.append(reason("source", "facts_missing", source=offer.id, field="facts.title"))
        if not (facts.byline or "").strip():
            problems.append(
                reason("source", "facts_missing", source=offer.id, field="facts.byline")
            )
        if not any(part.strip() for part in facts.body):
            problems.append(reason("source", "facts_missing", source=offer.id, field="facts.body"))
    elif offer.kind == "image":
        caption = facts.caption or (picture.caption if picture else None) or ""
        credit = facts.credit or (picture.credit if picture else None) or ""
        if picture is None:
            problems.append(reason("source", "image_missing", source=offer.id))
        else:
            if of(picture).affordance.refusal is not None:
                problems.append(
                    reason(
                        "source",
                        "image_unavailable",
                        source=offer.id,
                        cause=str(of(picture).affordance.refusal),
                    )
                )
            elif not (picture.url or "").strip():
                problems.append(reason("source", "image_missing", source=offer.id))
        if not caption.strip():
            problems.append(reason("source", "caption_missing", source=offer.id))
        if not credit.strip():
            problems.append(reason("source", "credit_missing", source=offer.id))
    elif offer.kind == "events":
        if not facts.zone:
            problems.append(reason("source", "facts_missing", source=offer.id, field="facts.zone"))
        else:
            try:
                ZoneInfo(facts.zone)
            except ZoneInfoNotFoundError:
                problems.append(reason("source", "zone_invalid", source=offer.id, zone=facts.zone))
        if not facts.events:
            problems.append(
                reason("source", "facts_missing", source=offer.id, field="facts.events")
            )
        for event in facts.events:
            if not event.id or not event.label or _aware(event.at) is None:
                problems.append(
                    reason(
                        "source",
                        "event_invalid",
                        source=offer.id,
                        event=event.id or "unidentified",
                        need="id, label, aware at",
                    )
                )
    return problems


def _score(offer: SectionOffer) -> float:
    base = float(CAPABILITY_SCORE[offer.kind])
    caps = set(offer.capabilities)
    has_image = offer.picture is not None and of(offer.picture).affordance.refusal is None
    if offer.kind == "release" and has_image and "tracklist" in caps:
        base += 5.0
    if offer.kind == "article" and "body" in caps and "deck" in caps:
        base += 4.0
    if offer.kind == "image" and has_image:
        base += 3.0
    return base


def _has_picture(offer: SectionOffer) -> bool:
    return (
        offer.picture is not None
        and of(offer.picture).affordance.refusal is None
        and bool((offer.picture.url or "").strip())
    )


def _refused(reasons: list[Reason], **fields: object) -> Resolution:
    return Resolution(status="refused", reasons=tuple(reasons), **fields)  # type: ignore[arg-type]


def resolve_section(contract: SectionContract, input_: SectionInput) -> Resolution:
    """Resolve the request into ordered atomic blocks, or refuse with structured reasons."""
    reasons: list[Reason] = []
    if input_.mode not in ("derived", "arranged"):
        return _refused([reason("section", "mode_unknown", mode=str(input_.mode))])
    constraints = input_.constraints
    allowed = constraints.allowed_kinds or ("release", "article", "image", "events")
    reasons.append(
        reason(
            "section",
            "mode_selected",
            mode=input_.mode,
            section_id=input_.id,
            name=input_.name,
            kinds=len(allowed),
        )
    )
    for requirement in constraints.require:
        if requirement.code not in SUPPORTED_REQUIRE:
            return _refused([reason("constraint", "unknown_code", code=requirement.code)])
    for obligation in (*contract.obligations, *constraints.obligations):
        if obligation.code in ("together", "subordinate") and obligation.max_gap_px is None:
            return _refused(
                [
                    reason(
                        "constraint",
                        "obligation_invalid",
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
                        "constraint",
                        "obligation_invalid",
                        code=obligation.code,
                        a=obligation.a or "-",
                        b=obligation.b or "-",
                    )
                ]
            )
    forbidden = set(constraints.forbidden)
    offers = {offer.id: offer for offer in input_.sources}
    eligible: dict[str, SectionOffer] = {}
    excluded_ids: list[str] = []
    for offer_id, offer in offers.items():
        if offer_id in forbidden:
            problem = [reason("section", "source_forbidden", source=offer_id)]
        elif offer.kind not in allowed:
            problem = [
                reason(
                    "section",
                    "kind_not_allowed",
                    source=offer_id,
                    kind=offer.kind,
                    allowed=len(allowed),
                )
            ]
        else:
            problem = _offer_problems(offer)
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
                    [*reasons, reason("constraint", "assignment_duplicate", source=offer_id)]
                )
            seen_assignments.add(offer_id)
            if offer_id not in offers:
                return _refused(
                    [*reasons, reason("constraint", "assignment_unknown", source=offer_id)]
                )
        assigned_ids = [offer_id for offer_id in assignments if offer_id in eligible]
        reasons.append(
            reason(
                "section",
                "assignments_explicit",
                mode="arranged",
                assigned=len(assigned_ids),
                excluded=len(excluded_ids),
            )
        )
    else:
        kind_rank = {kind: index for index, kind in enumerate(contract.reading_order)}
        assigned_ids = [
            offer_id
            for offer_id, _offer in sorted(
                eligible.items(),
                key=lambda pair: (
                    kind_rank.get(pair[1].kind, 99),
                    pair[1].priority,
                    pair[0],
                ),
            )
        ]
        reasons.append(
            reason(
                "section",
                "assignments_derived",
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
                    "section",
                    "empty_section",
                    fix="supply at least one eligible source",
                ),
            ],
            excluded=tuple(excluded_ids),
        )
    assigned = [eligible[offer_id] for offer_id in assigned_ids]
    featured: SectionOffer
    if input_.mode == "arranged":
        requested = constraints.featured_source
        if requested:
            if requested not in offers:
                return _refused(
                    [*reasons, reason("constraint", "featured_unknown", source=requested)],
                    excluded=tuple(excluded_ids),
                )
            if requested not in assigned_ids:
                return _refused(
                    [
                        *reasons,
                        reason(
                            "constraint",
                            "featured_not_assigned",
                            source=requested,
                            fix="add source to assignments and allowed kinds",
                        ),
                    ],
                    excluded=tuple(excluded_ids),
                )
            featured = eligible[requested]
            reasons.append(
                reason("constraint", "featured_source_satisfied", source=requested, mode="arranged")
            )
        else:
            featured = min(assigned, key=lambda o: (-_score(o), o.priority, o.id))
            reasons.append(
                reason(
                    "section",
                    "feature_default_assigned",
                    featured_source=featured.id,
                    kind=featured.kind,
                    score=_score(featured),
                )
            )
    else:
        featured = min(assigned, key=lambda o: (-_score(o), o.priority, o.id))
        reasons.append(
            reason(
                "section",
                "feature_derived",
                featured_source=featured.id,
                kind=featured.kind,
                score=_score(featured),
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
        image_offers = [o for o in assigned if o.kind == "image" and _has_picture(o)]
        if image_offers:
            hero = image_offers[0]
            hero_rule = "supporting_image_for_feature_without_image"
        else:
            pictured = [o for o in assigned if _has_picture(o)]
            if pictured:
                hero = pictured[0]
                hero_rule = "first_supporting_image"
    if hero is not None:
        reasons.append(
            reason(
                "layout",
                "hero_image_selected",
                source=hero.id,
                rule=hero_rule,
                asset=hero.picture.url if hero.picture and hero.picture.url else "unidentified",
            )
        )
    else:
        reasons.append(reason("layout", "no_image_available", note="text-first fallback"))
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
                    "palette",
                    "source_unavailable",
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
                    reason("constraint", "optional_unknown", source=offer_id),
                ],
                excluded=tuple(excluded_ids),
            )
        if offer_id in assigned_ids:
            optional.append(offer_id)
    if featured.id in optional or (hero is not None and hero.id in optional):
        return _refused(
            [
                *reasons,
                reason(
                    "constraint",
                    "optional_protected",
                    source=(
                        featured.id
                        if featured.id in optional
                        else (hero.id if hero is not None else featured.id)
                    ),
                ),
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
                        reason("constraint", "reading_order_duplicate", source=offer_id),
                    ],
                    excluded=tuple(excluded_ids),
                )
            seen_order.add(offer_id)
            if offer_id not in assigned_ids:
                return _refused(
                    [
                        *reasons,
                        reason("constraint", "reading_order_unknown", source=offer_id),
                    ],
                    excluded=tuple(excluded_ids),
                )
        missing = [offer_id for offer_id in assigned_ids if offer_id not in seen_order]
        if missing:
            return _refused(
                [
                    *reasons,
                    reason(
                        "constraint",
                        "reading_order_incomplete",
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
        elif code == "kinds_allowed":
            ok = all(offer.kind in allowed for offer in assigned)
        elif code == "palette_from":
            ok = (
                palette_source is not None and palette_source.id == source
                if source
                else palette_source is not None
            )
        elif code == "timeline_sole_presentation":
            ok = (
                source in assigned_ids and eligible[source].kind == "events"
                if source
                else any(offer.kind == "events" for offer in assigned)
            )
        elif code == "release_as_card":
            ok = (
                source in assigned_ids
                and eligible[source].kind == "release"
                and source != featured.id
                and (hero is None or source != hero.id)
                if source
                else any(
                    offer.kind == "release"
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
                        "constraint",
                        "require_unsatisfied",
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
    )
