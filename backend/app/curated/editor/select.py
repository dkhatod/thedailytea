"""Choosing the features: one item at a time, by points, with variety and a budget.

Design §7.2 states the two steps after the signals: variety lowers the score of
what is like what was just picked, and the budget stops the loop when the
sitting's minutes are spent. Design §5.1 says why the loop may be bold: every item
the edition does not feature is still a rundown row, so curation is emphasis and
never exclusion.

An item with no reason the paper can print is not featured. That is the smallest
form of the rule "every feature has a reason": a signal that could not state its
fact truthfully is worth nothing and says nothing, and an item that earns nothing
stays in the rundown.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from app.curated.contracts.bid_terms import BidTerm
from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import Mode, Reason
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form import form_of

from .constants import (
    CARRY_OVER_DAYS,
    CATCH_UP_FEATURE_SHARE,
    COMING_UP_KINDS,
    FEATURES_PER_SITTING,
    NOTICES_PER_SITTING,
    SITTING_MINUTES,
    VARIETY_PENALTY_KIND,
    VARIETY_PENALTY_SOURCE,
)
from .eligibility import eligibility_of
from .modes import (
    can_feature,
    can_trust_length,
    may_print,
    mode_of,
    printed_cut,
    read_cost,
)
from .signals import age_days, pool_cadence, score
from .stories import coverage_points
from .treatment import always_first, feature_reason, may_feature
from .types import Edition, Placement


def feature_cap(edition: Edition) -> int:
    """How many reading features this sitting fills with its minutes."""
    return _quota(edition, FEATURES_PER_SITTING[edition.preset.time])


def notice_cap(edition: Edition) -> int:
    """How many notices this sitting gives room to. They spend no minutes."""
    return _quota(edition, NOTICES_PER_SITTING[edition.preset.time])


def _quota(edition: Edition, base: int) -> int:
    """What `lean` does to a quota: catch up wants more rundown, so it is halved."""
    if edition.preset.lean == "catch up":
        return max(1, math.ceil(base * CATCH_UP_FEATURE_SHARE))
    return base


def eligible(item: ItemFacts, edition: Edition, *, ignore_history: bool = False) -> bool:
    """Whether the paper may feature this item today at all.

    Today's items may be featured. An older one is a carry-over, and the owner
    allows it once: within `CARRY_OVER_DAYS`, never featured, never opened. An item
    with no date is taken as today's: the pool is the day's material.

    `ignore_history` is the last rung of the feature ladder, and it exists because history
    can eat a whole paper: a reader who composed ten times in a day, or a pool that has been
    featured for a week, leaves nothing the paper "may" feature, and the edition then printed
    one strip and no body at all (edition 49, 3 Dec 2026: 106 of 185 items already featured,
    `features: 0`). A repeated story with a stated reason is a better paper than no reading,
    so the caller may admit the day's best article and name the repeat.
    """
    age = age_days(item, edition.date)
    if age is None or age <= 0:
        return True
    if age > CARRY_OVER_DAYS:
        return False
    if ignore_history:
        return True
    return (
        item.item_id not in edition.history.featured and item.item_id not in edition.history.opened
    )


def select(
    edition: Edition,
    *,
    budget: int | None = None,
    fallback: bool = True,
    penalties: Mapping[str, int] | None = None,
    coverage: Mapping[str, int] | None = None,
    cadence: Mapping[str, int] | None = None,
    cut_rule: CutRule,
    bids: Sequence[BidTerm],
    eligibility: EligibilityRules | None = None,
    words_per_minute: int = 238,
) -> list[Placement]:
    """The features, in the order the selector picked them, each with its weight.

    Two quotas run at once (owner, plan §8.0): reading features fill the sitting's
    minutes up to `FEATURES_PER_SITTING`, and notices take up to
    `NOTICES_PER_SITTING` without spending a minute. One quota filling never stops
    the other, so a watching day still gives the reader something to read.

    An empty list is a real answer: it says the day has nothing the paper may
    feature, and the plan then states a **rundown edition** — a cover and every
    item as a row (owner, 16 November 2026, plan §8.0).

    `penalties` seeds the variety score with picks already made elsewhere, so the
    desk loop remembers what the lead and earlier desks took instead of starting
    from zero (ADR-0088 a10 §6d). It is not mutated. `coverage` is the capped
    cross-source signal of a story whose principal is this item, scored once and
    never as a second feature for the same event.

    `fallback` says whether `_one_brief` may give a day of briefs its one feature. Only
    the whole day's selection may: a desk, and each offer the pooled loop makes, must be
    able to come back empty. Otherwise every one-minute item becomes a feature of its own
    — 49 previews in News alone on `live-2026-11-16-refetched-desks`, 35 of a 48-minute
    sitting and 37 A4 pages (DK0405).

    `cadence` is the table this edit already measured, so each score reuses it
    (ADR-0108). An omitted table is measured once from this call's pool.
    """
    table = cadence if cadence is not None else pool_cadence(edition.pool)
    sitting = SITTING_MINUTES[edition.preset.time] if budget is None else budget

    def fill(*, ignore_history: bool) -> list[Placement]:
        """The sitting's picks, from a pool the history may or may not have shut out."""
        candidates = [
            item
            for item in edition.pool
            if eligibility_of(item, eligibility).eligible  # a style row or form may refuse
            and form_of(item) != "commerce"  # a deals post is never a feature, never a lead
            and eligible(item, edition, ignore_history=ignore_history)
            and can_feature(item, cut_rule)
            and may_feature(item, edition)
            and (edition.source_desks is None or item.text_extent != "excerpt")
        ]
        picks: list[Placement] = []
        carried = dict(penalties or {})
        remaining = sitting
        readings, notices = 0, 0
        while candidates:
            best = _best(
                candidates,
                edition,
                remaining,
                carried,
                readings=readings,
                notices=notices,
                coverage=coverage,
                cadence=table,
                bids=bids,
                cut_rule=cut_rule,
                words_per_minute=words_per_minute,
            )
            if best is None:
                break
            item, net, weight, reasons = best
            mode = mode_of(item, edition.preset, remaining_minutes=remaining)
            picks.append(
                Placement(
                    item=item,
                    mode=mode,
                    weight=weight,
                    net_weight=net,
                    reasons=tuple(reasons),
                )
            )
            if mode == "notice":
                notices += 1
            else:
                readings += 1
                remaining -= read_cost(
                    item,
                    mode,
                    cut=printed_cut(item, mode, cut_rule, words_per_minute),
                    words_per_minute=words_per_minute,
                )
            candidates = [c for c in candidates if c.item_id != item.item_id]
            _lower_scores(candidates, item, carried)
        return picks

    chosen = fill(ignore_history=False)
    if not chosen and fallback:
        # **History may not print an empty paper.** A pool whose items were all featured already
        # leaves the selector with nothing it "may" feature, and edition 49 then printed one
        # strip with no body at all (3 Dec 2026: 106 of 185 items featured, `features: 0`). The
        # repeat rung fills the same sitting from the same pool, and every pick states the
        # repeat, so the reader gets reading and the colophon can explain what came back.
        chosen = [_repeat(placement, edition) for placement in fill(ignore_history=True)]
    if not chosen and fallback:
        chosen = _one_brief(
            edition,
            sitting,
            coverage=coverage,
            cadence=table,
            cut_rule=cut_rule,
            bids=bids,
            eligibility=eligibility,
        )
    if not chosen and fallback:
        # **History may not print an empty paper.** A pool whose items were all featured
        # already leaves the paper one strip and no body; the repeat rung admits the day's
        # best printable article and says so, so the reader gets reading and the colophon can
        # explain why a story came back (edition 49, 3 Dec 2026).
        chosen = _one_brief(
            edition,
            sitting,
            coverage=coverage,
            cadence=table,
            cut_rule=cut_rule,
            bids=bids,
            eligibility=eligibility,
            ignore_history=True,
        )
    return chosen


def _repeat(placement: Placement, edition: Edition) -> Placement:
    """One pick of the repeat rung, with the decision it rests on stated as a reason.

    A repeated story is the reader's to see: the record names the item, how much history shut
    the fresh material out, and the size of the pool it was shut out of.
    """
    repeat = Reason(
        kind="editor",
        code="editor.repeat_history",
        params={
            "item": placement.item.item_id,
            "featured": len(edition.history.featured),
            "opened": len(edition.history.opened),
            "pool": len(edition.pool),
        },
    )
    return replace(placement, reasons=(*placement.reasons, repeat))


def _one_brief(
    edition: Edition,
    sitting: int,
    *,
    coverage: Mapping[str, int] | None = None,
    cadence: Mapping[str, int] | None = None,
    cut_rule: CutRule,
    bids: Sequence[BidTerm],
    eligibility: EligibilityRules | None = None,
    words_per_minute: int = 238,
    ignore_history: bool = False,
) -> list[Placement]:
    """The one feature a day of briefs still gets: its longest item, printed small.

    Design §5.1: "a short edition is a rundown with one feature". A real day can
    hold nothing above the feature floor (`modes.can_feature`) — 12 one-minute
    items on 13 November 2026 — and the paper still needs a cover, because the
    plan's lead must be one of its features (`contracts.editorial`). So the
    longest printable item is featured, in the mode `mode_of` gives it: a preview,
    which prints the opening and says how much more there is.
    """
    printable = [
        item
        for item in edition.pool
        if eligibility_of(item, eligibility).eligible  # the same rule holds on fallback
        and form_of(item) != "commerce"  # a deals post is never a feature, so never a lead
        and eligible(item, edition, ignore_history=ignore_history)
        and may_print(item)
        and may_feature(item, edition)
        and can_trust_length(item)
        and item.kind not in COMING_UP_KINDS
        and (edition.source_desks is None or item.text_extent != "excerpt")
    ]
    scored = []
    for item in printable:
        points, reasons = score(item, edition, remaining=sitting, cadence=cadence, bids=bids)
        sources = (coverage or {}).get(item.item_id, 1)
        if extra := coverage_points(sources):
            points += extra
            reasons = [
                *reasons,
                Reason(kind="editor", code="story_coverage", params={"sources": sources}),
            ]
        if reasons:
            treatment = feature_reason(item, edition)
            scored.append(
                (
                    int(always_first(item, edition)),
                    _minutes(item),
                    points,
                    item,
                    [*reasons, *([treatment] if treatment is not None else [])],
                )
            )
    if not scored:
        return []
    _, _, weight, item, reasons = max(
        scored, key=lambda row: (row[0], row[1], row[2], row[3].item_id)
    )
    mode = mode_of(item, edition.preset, remaining_minutes=sitting)
    if ignore_history:
        # The rung states itself, because a repeated story is a decision the reader is owed:
        # `{kind, code, params}` naming the history that shut the day's fresh material out.
        reasons = [
            *reasons,
            Reason(
                kind="editor",
                code="editor.repeat_history",
                params={
                    "item": item.item_id,
                    "featured": len(edition.history.featured),
                    "opened": len(edition.history.opened),
                    "pool": len(edition.pool),
                },
            ),
        ]
    if (
        edition.source_desks is not None
        and read_cost(
            item,
            mode,
            cut=printed_cut(item, mode, cut_rule, words_per_minute),
            words_per_minute=words_per_minute,
        )
        > sitting
    ):
        return []
    return [
        Placement(item=item, mode=mode, weight=weight, net_weight=weight, reasons=tuple(reasons))
    ]


def _best(
    candidates: list[ItemFacts],
    edition: Edition,
    remaining: int,
    penalties: dict[str, int],
    *,
    readings: int,
    notices: int,
    coverage: Mapping[str, int] | None = None,
    cadence: Mapping[str, int] | None = None,
    bids: Sequence[BidTerm],
    cut_rule: CutRule,
    words_per_minute: int,
) -> tuple[ItemFacts, int, int, list] | None:
    """The best candidate, its net, its clamped weight and its reasons.

    The key is `(always first, net, spends the sitting, substance, item id)`: the
    **net** score orders, not the clamped one, so a variety penalty lowers a
    candidate instead of tying it at zero with a stranger (ADR-0088 a10 §6d). The
    item's own `weight` stays the contract's non-negative value.
    """
    best: tuple[ItemFacts, int, int, list] | None = None
    best_key: tuple[int, int, int, int, str] | None = None
    for item in candidates:
        points, reasons = score(item, edition, remaining=remaining, cadence=cadence, bids=bids)
        if not reasons:
            continue
        sources = (coverage or {}).get(item.item_id, 1)
        if extra := coverage_points(sources):
            points += extra
            reasons = [
                *reasons,
                Reason(kind="editor", code="story_coverage", params={"sources": sources}),
            ]
        net = points - penalties.get(item.item_id, 0)
        weight = max(0, net)
        mode = mode_of(item, edition.preset, remaining_minutes=remaining)
        if not _has_room(edition, mode, readings=readings, notices=notices):
            continue
        # The room this feature needs is what the paper will print of it, never the
        # source's whole length: a 21-minute article cut to 3 minutes fits the sitting.
        if (
            read_cost(
                item,
                mode,
                cut=printed_cut(item, mode, cut_rule, words_per_minute),
                words_per_minute=words_per_minute,
            )
            > remaining
        ):
            continue
        treatment = feature_reason(item, edition)
        if treatment is not None:
            reasons = [*reasons, treatment]
        key = (
            int(always_first(item, edition)),
            net,
            _spends_the_sitting(item, mode),
            _substance(item, mode),
            item.item_id,
        )
        if best_key is None or key > best_key:
            best, best_key = (item, net, weight, reasons), key
    return best


def variety_penalties(chosen: Sequence[Placement], pool: Sequence[ItemFacts]) -> dict[str, int]:
    """The variety penalty every item in the pool carries after those picks.

    A pure function of what was picked, so the desk loop can state the same
    penalties `select` would have accumulated had every pick happened in one call.
    """
    penalties: dict[str, int] = {}
    for item in pool:
        penalty = 0
        for placement in chosen:
            if item.source_id == placement.item.source_id:
                penalty += VARIETY_PENALTY_SOURCE
            if item.kind == placement.item.kind:
                penalty += VARIETY_PENALTY_KIND
        if penalty:
            penalties[item.item_id] = penalty
    return penalties


def _lower_scores(
    candidates: list[ItemFacts], picked: ItemFacts, penalties: dict[str, int]
) -> None:
    """Variety: what is like what was just picked is worth less (design §7.2)."""
    for item in candidates:
        penalty = 0
        if item.source_id == picked.source_id:
            penalty += VARIETY_PENALTY_SOURCE
        if item.kind == picked.kind:
            penalty += VARIETY_PENALTY_KIND
        penalties[item.item_id] = penalties.get(item.item_id, 0) + penalty


def _has_room(edition: Edition, mode: Mode, *, readings: int, notices: int) -> bool:
    """Whether one of the two quotas still has room for a feature in this mode."""
    if mode == "notice":
        return notices < notice_cap(edition)
    return readings < feature_cap(edition)


def _spends_the_sitting(item: ItemFacts, mode: Mode) -> int:
    """Two items of one weight: the paper gives the sitting something to read first."""
    return 1 if read_cost(item, mode) > 0 else 0


def _substance(item: ItemFacts, mode: Mode) -> int:
    """The tie-break inside one net weight: what the reader gets for the room.

    Two reading candidates of the same weight are separated by the minutes the
    reader actually reads in this mode, so the substantial piece wins and the crumb
    does not (ADR-0088 a10 §6d). A notice is the other grammar: it is a title and a
    length, so two equal notices still put the shorter one first.
    """
    if mode == "notice":
        return -_minutes(item)
    return read_cost(item, mode)


def _minutes(item: ItemFacts) -> int:
    """The item's stated length in its own unit, or zero when it states none."""
    return item.length.value if item.length is not None else 0
