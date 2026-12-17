"""Assembling the editorial plan: the one document the composer reads.

The plan is a partition of the pool (contract rule: each item is a feature, a
pairing line, an upcoming notice, or a rundown row, once). Counts and the edition's
own minutes are computed here, never typed, so the cover's statement cannot
disagree with what is printed.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from app.curated.contracts.bid_terms import BidTerm
from app.curated.contracts.body_cut import BodyCut, CutRule
from app.curated.contracts.common import SCHEMA_VERSION, Mode, Reason
from app.curated.contracts.editorial import (
    AlsoLine,
    Counts,
    EditorialPlan,
    Extent,
    Feature,
    Inputs,
)
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.style import Style

from .constants import RUNDOWN_ROWS, SITTING_MINUTES
from .cut import choose_cut
from .cut import refusal as cut_refusal
from .direction import build_direction, printed_items, text_run
from .ledger import build as build_ledger
from .longread import long_read_reason, paced_items, pacing
from .modes import printed_cut
from .order import (
    by_weight,
    capped_rows,
    coming_up_items,
    eligible_leads,
    pairings,
    reading_order,
    row_minutes,
    row_reasons,
    rundown,
    totals,
)
from .quotes import with_quote_display
from .route import RouteDecision, seed_decision, seed_decisions, select_routes
from .select import select
from .signals import pool_cadence
from .types import EditError, Edition, Placement, PreviewPresetRefused


@dataclass(frozen=True)
class PlanVariant:
    """One whole paper the judge may choose, with the decision that made it.

    `reason` names the axis decision; `lead_reason` is present on every variant so
    the composer can state the lead on the winning paper whatever axis won.
    `PlanSet` is editor-internal: a stored edition keeps its existing schema.
    """

    plan: EditorialPlan
    axis: Literal["incumbent", "lead", "form"]
    reason: Reason
    lead_reason: Reason


@dataclass(frozen=True)
class PlanSet:
    """The incumbent and every alternate form and lead of one edition."""

    variants: tuple[PlanVariant, ...]


def _require_style() -> Style:
    """A desk plan cannot resolve claims without the paper's style records."""
    raise EditError("a desk plan needs the style's section records")


def make_plan(
    edition: Edition,
    *,
    cut_rule: CutRule,
    words_per_minute: int = 238,
    cadence: Mapping[str, int] | None = None,
    no_fit_ids: Collection[str] = (),
    style: Style | None = None,
    lead_override: Placement | None = None,
    route_override: RouteDecision | None = None,
) -> EditorialPlan:
    """One cut of one day: the features, the order, the pairings and the rundown.

    ADR-0108: the pool's cadence is measured here, once, and handed to every path
    that scores this pool. Desk plans replace the pool for each desk and each
    pooled offer, so those sub-editions measure their own pools once each instead;
    measuring the full pool here would change their rarity.
    """
    if any(item.schema_version != SCHEMA_VERSION for item in edition.pool):
        raise EditError("new compositions require facts schema version 3")
    if edition.facts_version == SCHEMA_VERSION and edition.preset.articles == "preview":
        raise PreviewPresetRefused("schema 5 refuses articles='preview'")
    rules = style.eligibility if style is not None else EligibilityRules()
    # A price is a choice, so the style states it: no module-level fallback, and a paper
    # made without its style records no bid at all.
    bids = style.bid_terms.priced() if style is not None else ()
    if edition.source_desks is not None:
        from .desk_plan import make_desk_plan

        return _with_direction(
            make_desk_plan(
                edition,
                cut_rule=cut_rule,
                style=style or _require_style(),
                words_per_minute=words_per_minute,
                lead_override=lead_override,
                eligibility=rules,
            ),
            edition,
            cut_rule=cut_rule,
            words_per_minute=words_per_minute,
            style=style,
            route_override=route_override,
            eligibility=rules,
        )
    table = cadence if cadence is not None else pool_cadence(edition.pool)
    features = select(
        edition,
        cadence=table,
        cut_rule=cut_rule,
        eligibility=rules,
        bids=bids,
    )
    # The lead is chosen from pre-cut features: a cut can never elect the item it lengths.
    pre_lead = eligible_leads(features, rules)[0].item_id if features else None
    cuts, refused, kept = _cut_features(
        features,
        cut_rule=cut_rule,
        words_per_minute=words_per_minute,
        lead_id=pre_lead or "",
        no_fit_ids=no_fit_ids,
    )
    lead = eligible_leads(kept, rules)[0].item_id if kept else None
    lead_reason: Reason | None = None
    if lead is not None and lead != pre_lead:
        # One bounded recut: the two roles change once, after demotions, never in a loop.
        cuts, refused, kept = _recut_roles(
            kept,
            cuts=cuts,
            refused=refused,
            cut_rule=cut_rule,
            words_per_minute=words_per_minute,
            from_lead=pre_lead or "",
            to_lead=lead,
        )
        lead = eligible_leads(kept, rules)[0].item_id if kept else None
        lead_reason = (
            Reason(
                kind="editor",
                code="cut.lead_reassigned",
                params={"from": pre_lead or "", "to": str(lead)},
            )
            if lead is not None
            else None
        )
    features = kept
    grouped = coming_up_items(edition.pool, features, edition)
    if not features:
        return _with_direction(
            _rundown_edition(
                edition,
                grouped,
                words_per_minute,
                cadence=table,
                refused=refused,
                eligibility=rules,
                bids=bids,
            ),
            edition,
            cut_rule=cut_rule,
            words_per_minute=words_per_minute,
            style=style,
            route_override=route_override,
            eligibility=rules,
        )
    if lead_override is not None:
        wanted = lead_override.item.item_id
        chosen = next(
            (choice for choice in eligible_leads(features, rules) if choice.item_id == wanted),
            None,
        )
        if chosen is None:
            raise EditError(f"lead override {wanted!r} is not eligible in this edition")
        lead = chosen.item_id
    if lead is None:
        raise EditError("an edition with features has no lead")
    order = reading_order(features, lead)
    pairs = pairings(features, order, edition.pool, grouped, edition)
    full = rundown(edition.pool, features, pairs, grouped)
    groups, more = capped_rows(
        full,
        edition.pool,
        edition,
        cap=RUNDOWN_ROWS,
        cadence=table,
        eligibility=rules,
        bids=bids,
    )
    sums = totals(features, words_per_minute=words_per_minute)
    row_ids = {item for group in groups for item in group.item_ids}
    refused = {key: reason for key, reason in refused.items() if key in row_ids}
    rows = sum(len(group.item_ids) for group in groups)
    plan = EditorialPlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        date=edition.date,
        label=edition.label,
        inputs=_inputs(edition),
        lead=lead,
        features=[
            _feature(
                placement,
                cut=cuts.get(placement.item.item_id),
                reasons=([lead_reason] if lead_reason and placement.item.item_id == lead else ()),
            )
            for placement in by_weight(features)
        ],
        order=order,
        pairings=pairs,
        rundown=groups,
        rundown_more=more,
        coming_up=grouped,
        rundown_reasons={**row_reasons(edition, groups, rules), **refused},
        extent=Extent(read=sums["read"], watch=sums["watch"], listen=sums["listen"]),
        counts=Counts(features=len(features), rundown=rows),
    )
    return _with_direction(
        _with_ledger(plan, edition, words_per_minute, cuts=cuts),
        edition,
        cut_rule=cut_rule,
        words_per_minute=words_per_minute,
        style=style,
        route_override=route_override,
        eligibility=rules,
    )


def _cut_features(
    placements: Sequence[Placement],
    *,
    cut_rule: CutRule,
    words_per_minute: int,
    lead_id: str,
    no_fit_ids: Collection[str],
) -> tuple[dict[str, BodyCut], dict[str, Reason], list[Placement]]:
    """One cut per article: the lead takes the lead window, the rest the featured window."""
    cuts: dict[str, BodyCut] = {}
    refused: dict[str, Reason] = {}
    kept: list[Placement] = []
    for placement in placements:
        item = placement.item
        if item.kind != "article" or item.text_extent != "full":
            kept.append(placement)
            continue
        role = "lead" if item.item_id == lead_id else "featured"
        cut = choose_cut(item, cut_rule.for_role(role), words_per_minute, role=role)
        if cut is None or item.item_id in no_fit_ids:
            refused[item.item_id] = (
                Reason(kind="room", code="room.cut_no_fit", params={"item_id": item.item_id})
                if item.item_id in no_fit_ids
                else cut_refusal(item, cut_rule, words_per_minute=words_per_minute)
            )
            continue
        cuts[item.item_id] = cut
        kept.append(placement)
    return cuts, refused, kept


def _recut_roles(
    kept: Sequence[Placement],
    *,
    cuts: Mapping[str, BodyCut],
    refused: Mapping[str, Reason],
    cut_rule: CutRule,
    words_per_minute: int,
    from_lead: str,
    to_lead: str,
) -> tuple[dict[str, BodyCut], dict[str, Reason], list[Placement]]:
    """The one recut after demotions: only the old and new lead can change role."""
    cuts = dict(cuts)
    refused = dict(refused)
    remaining = list(kept)
    by_id = {placement.item.item_id: placement for placement in remaining}
    for item_id in dict.fromkeys((from_lead, to_lead)):
        placement = by_id.get(item_id)
        if placement is None or placement.item.kind != "article":
            continue
        role = "lead" if item_id == to_lead else "featured"
        cut = choose_cut(placement.item, cut_rule.for_role(role), words_per_minute, role=role)
        if cut is None:
            cuts.pop(item_id, None)
            refused[item_id] = cut_refusal(
                placement.item, cut_rule, words_per_minute=words_per_minute
            )
            remaining.remove(placement)
        else:
            cuts[item_id] = cut
    return cuts, refused, remaining


def _with_direction(
    plan: EditorialPlan,
    edition: Edition,
    *,
    cut_rule: CutRule,
    words_per_minute: int = 238,
    style: Style | None = None,
    route_override: RouteDecision | None = None,
    eligibility: EligibilityRules | None = None,
) -> EditorialPlan:
    """Attach the edition's one art direction, and the per-item craft reasons.

    The record is built once, after the lead and the ledger, before the plan is returned
    (ADR-0088 amendment 11 §1). It is attached with a copy, so a plan the desk path already
    built is not rebuilt to hold it. Owner decision 23 is craft on EVERY long article, not
    a bold move, so each printed full article the paper could pace carries its own
    `art.long_read` / `art.long_read_refused` reason on the feature the reader taps. The
    codes this pass owns are dropped first, so re-cutting a plan states each one once.
    """
    facts = items_by_id(edition)
    features = [
        feature.model_copy(
            update={
                # The same helper the selector prices and the desk plan's ledger books: one
                # cut per feature, chosen for its role, so no two surfaces state two lengths.
                "cut": feature.cut
                or (
                    printed_cut(
                        facts[feature.item_id],
                        feature.mode,
                        cut_rule,
                        words_per_minute,
                        lead=feature.item_id == plan.lead,
                    )
                    if feature.item_id in facts
                    else None
                )
            }
        )
        if feature.mode == "full" and facts.get(feature.item_id) is not None
        else feature
        for feature in plan.features
    ]
    plan = plan.model_copy(update={"features": features})
    run = text_run(plan, facts)
    paced = set(paced_items(plan, facts, eligibility))
    pull = pacing(plan, facts, eligibility)
    owned = {"art.long_read", "art.long_read_refused"}
    features = [
        feature.model_copy(
            update={
                "reasons": [
                    *(reason for reason in feature.reasons if reason.code not in owned),
                    long_read_reason(plan, facts, feature.item_id, eligibility),
                ],
                "pull": pull.get(feature.item_id),
            }
        )
        if feature.item_id in paced
        else feature
        for feature in plan.features
    ]
    # Each desk seeds its own route and the desk that prints the most items owns the
    # edition's form (D17 (4), 1 December 2026); every matching route remains a
    # candidate for the one judge. Direction stamps the seed it is given and never
    # chooses (ADR 23).
    seeds: tuple[RouteDecision, ...] = ()
    if style is not None and route_override is None:
        items, entries = printed_items(plan, facts)
        decisions = select_routes(
            items,
            entries,
            style=style,
            desk_ids=style.desk_ids() if style else (),
            desks={desk.desk_id for desk in plan.desks if desk.item_ids},
        )
        printed_by_desk = {desk.desk_id: len(desk.item_ids) for desk in plan.desks}
        lead_desk = next((desk.desk_id for desk in plan.desks if desk.lead == plan.lead), None)
        seeds = seed_decisions(decisions, printed_by_desk=printed_by_desk)
        route_override = seed_decision(
            decisions,
            style=style,
            lead_desk=lead_desk,
            printed_by_desk=printed_by_desk,
            departments=sum(1 for desk in plan.desks if desk.item_ids),
        )
        plan = _with_route_seeds(plan, seeds, incumbent=route_override)
    return plan.model_copy(
        update={
            "art": build_direction(
                plan,
                facts,
                run=run,
                style=style,
                route_override=route_override,
                routes=seeds,
                held=_partition(plan),
            ),
            "features": with_quote_display(features, facts, pull, style=style),
            "text_run": run,
        }
    )


def _partition(plan: EditorialPlan) -> dict[str, tuple[str, ...]]:
    """Each desk and the items it holds this day, in the plan's own desk order.

    The plan's desk records are the partition's one statement (`editor.desk_plan` builds
    them). It is read here only to say where a shape's material stood when a route could not
    seat on the desk it named (`editor.route.held_by`).
    """
    return {desk.desk_id: tuple(desk.item_ids) for desk in plan.desks if desk.item_ids}


def _with_route_seeds(
    plan: EditorialPlan,
    seeds: Sequence[RouteDecision],
    *,
    incumbent: RouteDecision | None,
) -> EditorialPlan:
    """State each desk's route seed on that desk, and which seed the paper prints.

    The form the paper composes is one record (`art.route`); the rest of a day's routes
    are decisions about their own desks, so they ride the desk's reasons. A reader asking
    "why does Watching print like this?" finds the route there instead of nowhere.
    """
    if not seeds:
        return plan
    by_desk = {seed.route.desk_id: seed for seed in seeds}
    desks = []
    for desk in plan.desks:
        seed = by_desk.get(desk.desk_id)
        if seed is None:
            desks.append(desk)
            continue
        seed_reason = Reason(
            kind="editor",
            code="route.desk",
            params={
                "route_id": seed.route.route_id,
                "form": seed.selection.form,
                "rung": seed.rung,
                "entries": seed.selection.entries,
                "incumbent": 1 if seed is incumbent else 0,
            },
        )
        desks.append(
            desk.model_copy(
                update={
                    "reasons": [
                        *(one for one in desk.reasons if one.code != "route.desk"),
                        seed_reason,
                    ]
                }
            )
        )
    return plan.model_copy(update={"desks": desks})


def _with_ledger(
    plan: EditorialPlan,
    edition: Edition,
    words_per_minute: int,
    cuts: Mapping[str, BodyCut] | None = None,
) -> EditorialPlan:
    """Attach the ledger to a plan built on the path without desks."""
    sitting = SITTING_MINUTES[edition.preset.time]
    # Every item the plan prints owns words: the feature's body in its mode, and a row's
    # own headline and line. The ledger prices them once; the extent below reads that
    # same figure instead of keeping a second, feature-only estimate.
    printed: dict[str, Mode] = {feature.item_id: feature.mode for feature in plan.features}
    for item_id in [
        *(item for group in plan.rundown for item in group.item_ids),
        *(item for pair in plan.pairings for item in pair.item_ids),
        *plan.coming_up,
    ]:
        printed[item_id] = "notice"
    ledger = build_ledger(
        sitting=sitting,
        words_per_minute=words_per_minute,
        modes={feature.item_id: feature.mode for feature in plan.features},
        printed=printed,
        pool=edition.pool,
        desks=plan.desks,
        room={},
        left={},
        extent=plan.extent,
        counts={"features": plan.counts.features, "rundown": plan.counts.rundown},
        cuts=cuts or {},
        watch=plan.extent.watch,
        listen=plan.extent.listen,
    )
    extent = plan.extent.model_copy(update={"read": ledger.number("edition.read").value})
    return plan.model_copy(update={"ledger": ledger.contract(), "extent": extent})


def _inputs(edition: Edition) -> Inputs:
    """The reader's choices the plan records, the same for either kind of plan."""
    return Inputs(
        preset=edition.preset,
        favourites=edition.favourites,
        reader_name=edition.reader_name,
        facts_version=edition.facts_version,
    )


def _feature(
    placement: Placement,
    also: Sequence[AlsoLine] = (),
    also_more: int = 0,
    *,
    cut: BodyCut | None = None,
    reasons: Sequence[Reason] = (),
) -> Feature:
    """One feature: its story members and the one cut the editor decided."""
    return Feature(
        item_id=placement.item.item_id,
        mode=placement.mode,
        weight=placement.weight,
        reasons=[*placement.reasons, *reasons],
        also=list(also),
        also_more=also_more,
        cut=cut,
    )


def _rundown_edition(
    edition: Edition,
    coming_up: Sequence[str],
    words_per_minute: int = 238,
    cadence: Mapping[str, int] | None = None,
    refused: Mapping[str, Reason] | None = None,
    eligibility: EligibilityRules | None = None,
    bids: Sequence[BidTerm] = (),
) -> EditorialPlan:
    """A day with nothing to feature: a cover, and every item as a rundown row.

    The owner's decision (16 November 2026, plan §8.0): when every source withheld
    its text, or nothing states a reason the paper can print, the edition still
    prints — it states that it is a **rundown edition**, names no lead and gives no
    item room. The cover carries the masthead and the edition statement; the groups
    carry every item. The contract ties the two shapes together
    (`contracts.editorial.EditorialPlan.kind`).
    """
    full = rundown(edition.pool, [], [], coming_up)
    groups, more = capped_rows(
        full,
        edition.pool,
        edition,
        cap=RUNDOWN_ROWS,
        cadence=cadence,
        bids=bids,
        eligibility=eligibility,
    )
    rows = sum(len(group.item_ids) for group in groups)
    spent = row_minutes(edition.pool, groups)
    if rows < 1:
        raise EditError(
            "no item in this pool can be printed: the rundown is empty, so there is no "
            "edition to make"
        )
    plan = EditorialPlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        date=edition.date,
        label=edition.label,
        inputs=_inputs(edition),
        kind="rundown",
        lead=None,
        features=[],
        order=[],
        pairings=[],
        rundown=groups,
        rundown_more=more,
        coming_up=list(coming_up),
        rundown_reasons={**row_reasons(edition, groups, eligibility), **(refused or {})},
        extent=Extent(
            read=spent.get("read", 0),
            watch=spent.get("watch", 0),
            listen=spent.get("listen", 0),
        ),
        counts=Counts(features=0, rundown=rows),
    )
    return _with_ledger(plan, edition, words_per_minute)


def items_by_id(edition: Edition) -> dict[str, ItemFacts]:
    """The pool, keyed the way the rest of the engine names items."""
    return {item.item_id: item for item in edition.pool}


def make_plan_set(
    edition: Edition,
    *,
    cut_rule: CutRule,
    words_per_minute: int = 238,
    cadence: Mapping[str, int] | None = None,
    no_fit_ids: Collection[str] = (),
    style: Style | None = None,
    executor: object | None = None,
) -> PlanSet:
    """Build the incumbent and one whole plan per admissible form and lead.

    Every alternate is rebuilt through `make_plan`, so the reading order, pairings,
    rundown and ledger agree with the lead and route it prints. Cover layouts are
    emitted by the flow's cover chooser, not here: they change the drawing, not the
    editorial plan. With one admissible form and one lead this emits one plan.
    """
    base = make_plan(
        edition,
        cut_rule=cut_rule,
        words_per_minute=words_per_minute,
        cadence=cadence,
        no_fit_ids=no_fit_ids,
        style=style,
    )
    facts = items_by_id(edition)
    lead_reason = _lead_reason(base, facts)
    variants = [PlanVariant(base, "incumbent", lead_reason, lead_reason)]
    placements = _placements(base, facts)
    # The alternate for a lead hands the editor the placement the day emitted, not an id: a
    # placement a desk gave room to may not be in the whole day's selection, and its own cut
    # and reasons are what the judge chose (`editor/desk_plan.py`).
    emitted = {placement.item.item_id: placement for placement in placements}
    lead_choices = list(eligible_leads(placements)[1:]) if placements else []
    decisions = []
    if style is not None and base.lead is not None:
        items, entries = printed_items(base, facts)
        decisions = list(
            select_routes(
                items,
                entries,
                style=style,
                desk_ids=style.desk_ids() if style else (),
                desks={desk.desk_id for desk in base.desks if desk.item_ids},
            )[1:]
        )
    # Every alternate is one whole `make_plan` over the same edition and the same base, so
    # the alternates are independent: measure them in one batch over the fan-out (the parent
    # already holds the edition), and append them in the editor's own order below.
    tasks = [
        (
            lambda choice=choice: make_plan(
                edition,
                cut_rule=cut_rule,
                words_per_minute=words_per_minute,
                cadence=cadence,
                no_fit_ids=no_fit_ids,
                style=style,
                lead_override=emitted[choice.item_id],
            )
        )
        for choice in lead_choices
    ]
    tasks += [
        (
            lambda decision=decision: make_plan(
                edition,
                cut_rule=cut_rule,
                words_per_minute=words_per_minute,
                cadence=cadence,
                no_fit_ids=no_fit_ids,
                style=style,
                route_override=decision,
            )
        )
        for decision in decisions
    ]
    if len(tasks) > 1 and executor is not None:
        alternates = executor.map(tasks)  # type: ignore[attr-defined]
    else:
        alternates = [task() for task in tasks]
    for index, choice in enumerate(lead_choices):
        variants.append(PlanVariant(alternates[index], "lead", choice.reason, choice.reason))
    offset = len(lead_choices)
    for index, decision in enumerate(decisions):
        alternate = alternates[offset + index]
        variants.append(
            PlanVariant(
                alternate,
                "form",
                decision.selection.reasons[0],
                _lead_reason(alternate, facts),
            )
        )
    return PlanSet(tuple(variants))


def _placements(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> list[Placement]:
    """The printed features back in the selector's shape, for the lead emitter."""
    return [
        Placement(
            item=facts[feature.item_id],
            mode=feature.mode,
            weight=feature.weight,
            reasons=tuple(feature.reasons),
            net_weight=feature.weight,
        )
        for feature in plan.features
        if feature.item_id in facts
    ]


def _lead_reason(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> Reason:
    """The reason a plan's lead was eligible, even on a variant built for a form."""
    if plan.lead is None:
        return Reason(
            kind="editor",
            code="editor.lead_eligible",
            params={
                "item": "",
                "rule": "rundown",
                "weight": 0,
                "minutes": 0,
                "worth": 0,
                "art_capacity": 1.0,
                "score": 0,
            },
        )
    choices = eligible_leads(_placements(plan, facts))
    return next(
        (choice.reason for choice in choices if choice.item_id == plan.lead),
        choices[0].reason,
    )
