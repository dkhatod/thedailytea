"""Desk-aware selection and assembly, separate from the legacy editor path."""

from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, datetime, timedelta

from app.curated.contracts.bid_terms import BidTerm
from app.curated.contracts.body_cut import CutRule
from app.curated.contracts.common import SCHEMA_VERSION, Mode, Reason
from app.curated.contracts.desk_records import FormatSpec
from app.curated.contracts.editorial import (
    ALSO_PRINT_LIMIT,
    Counts,
    DeskPlan,
    EditorialPlan,
    Extent,
    RundownGroup,
    RundownMore,
)
from app.curated.contracts.eligibility import EligibilityRules
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_route import stated_instant
from app.curated.contracts.minutes import floor_quarter, printed_words
from app.curated.contracts.style import Style

from .constants import BRIEFS_PER_DESK, RUNDOWN_ROWS, SITTING_MINUTES
from .dedup import merge_rule, without_repeats
from .desks import desk_for
from .ledger import build as build_ledger
from .ledger import room_shares, room_weights
from .modes import printed_cost, printed_cut, read_cost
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
from .select import notice_cap, select, variety_penalties
from .story_assembly import prepare
from .types import EditError, Edition, Placement

#: The seat ledger's reserved row price; not a desk, never printed as a room share.
ROW_RESERVE = "_printed_rows"


def listing_rows(
    style: Style,
    edition: Edition,
    *,
    pool: Sequence[ItemFacts],
    membership: Mapping[str, str],
    desk_ids: Sequence[str],
    desk_meta: Mapping[str, tuple[str, str]],
) -> dict[str, list[str]]:
    """The items each listing desk prints, in the order its group fact gives them.

    A format that states `listing_days` prints a listing of its own: its desk's claimed items
    whose group fact falls from the edition's day to that many days after it, on the clock the
    source states. A listing spends no reading minutes and is not a rundown row, so neither the
    selector nor the rundown cap chooses it (`capped_rows` sends a day of 60 events to More).
    An item outside the window, or one that states no time at all, stays in More: the reader
    still meets it, and the desk's reason states how many did.

    The answer holds only the desks that print a listing, and only when they have rows.
    """
    out: dict[str, list[str]] = {}
    for desk, (_name, fmt) in desk_meta.items():
        if desk not in desk_ids:
            continue
        spec: FormatSpec | None = style.formats.get(fmt)
        if spec is None or spec.listing_days is None or spec.group_by is None:
            continue
        first, after = _listing_window(edition.date, spec.listing_days)
        timed: list[tuple[datetime, str]] = []
        for item in pool:
            if membership.get(item.item_id) != desk:
                continue
            moment = stated_instant(spec.group_by, item)
            if moment is None or not first <= moment.date() < after:
                continue
            if _states_no_clock(moment):
                # The source stated a day and no clock, and its midnight is not a time the
                # reader can stand in a queue: the listing keeps its line in More instead of
                # printing "00:00 FAQs" as if a room opened then (1 Dec, Royal Albert Hall).
                continue
            timed.append((moment, item.item_id))
        if timed:
            timed.sort()
            out[desk] = [item_id for _moment, item_id in timed]
    return out


def _states_no_clock(moment: datetime) -> bool:
    """Whether a listing's own clock reads midnight, which is how a date-only listing arrives."""
    return moment.hour == 0 and moment.minute == 0


def untimed_listings(spec: FormatSpec, items: Sequence[ItemFacts]) -> int:
    """How many of one desk's listings state a day and no clock, so the desk can say so."""
    if spec.group_by is None:
        return 0
    return sum(
        1
        for item in items
        if (moment := stated_instant(spec.group_by, item)) is not None and _states_no_clock(moment)
    )


def _listing_spec(style: Style, meta: tuple[str, str]) -> FormatSpec | None:
    """The format row a desk prints in, when that format prints a listing of its own."""
    spec = style.formats.get(meta[1])
    return spec if spec is not None and spec.listing_days is not None else None


def _with_listing(
    groups: Sequence[RundownGroup],
    full: Sequence[RundownGroup],
    listed: Sequence[str],
) -> list[RundownGroup]:
    """The rundown with a listing desk's own rows added back to the group their kind reads in.

    The cap cut them (an event earns no reading weight), and the desk prints them in the order
    its group fact gives, so their place in the rundown's own order costs the page nothing. The
    plan then states what the paper prints, in the one place it states its rows.
    """
    if not listed:
        return list(groups)
    place = {item_id: group.group_id for group in full for item_id in group.item_ids}
    # A listing the cap already kept is a row twice if it is added again: the desk prints it
    # either way, and the plan states an item once (`EditorialPlan` refuses a double print).
    kept = {item_id for group in groups for item_id in group.item_ids}
    added: dict[str, list[str]] = defaultdict(list)
    for item_id in listed:
        group_id = place.get(item_id)
        if group_id is not None and item_id not in kept:
            added[group_id].append(item_id)
    out = [
        RundownGroup(
            group_id=group.group_id,
            item_ids=[*group.item_ids, *added.pop(group.group_id, [])],
            features=list(group.features),
        )
        for group in groups
    ]
    out.extend(
        RundownGroup(group_id=group_id, item_ids=ids) for group_id, ids in added.items() if ids
    )
    return out


def _listing_window(day: date, days: int) -> tuple[date, date]:
    """The days a listing reaches: the edition's own day, and the day it stops before."""
    return day, day + timedelta(days=days)


def _best_offer(offers: Sequence[tuple[str, Placement]]) -> tuple[str, Placement]:
    """The desk whose offer the paper values most, variety penalties included."""
    return max(offers, key=lambda offer: (offer[1].net_weight, offer[1].item.item_id))


def _select_desks(
    edition: Edition,
    membership: Mapping[str, str],
    *,
    cut_rule: CutRule,
    words_per_minute: int,
    coverage: Mapping[str, int],
    desk_ids: tuple[str, ...],
    desk_meta: Mapping[str, tuple[str, str]],
    reading_desks: tuple[str, ...],
    bids: Sequence[BidTerm],
    lead_override: str | None = None,
    eligibility: EligibilityRules | None = None,
) -> tuple[list[Placement], dict[str, int], dict[str, int], dict[str, float], str | None]:
    """Lead first, then each desk's share, then return unused minutes to the pool.

    `shares` is each reading desk's share of the sitting (§14.4 steps 3-4), which a
    briefing also reads as how many one-minute briefs it may list.
    """
    sitting = SITTING_MINUTES[edition.preset.time]
    # §14.4: room weights, the clamped day factor and the 60% cap decide the shares.
    # The lead is chosen before the cap is applied, so the cap cannot evict it.
    all_features = select(
        edition,
        coverage=coverage,
        cut_rule=cut_rule,
        eligibility=eligibility,
        bids=bids,
    )
    if not all_features:
        empty_shares = dict.fromkeys(reading_desks, 0)
        return [], dict.fromkeys(desk_ids, 0), empty_shares, {}, None
    choices = eligible_leads(all_features, eligibility)
    lead_id = choices[0].item_id
    if lead_override is not None:
        # A judge's lead must be a feature this desk selection can print. The cap in
        # `eligible_leads` ranks the default opening; it is not a ceiling on a choice
        # the editor already emitted for the judge.
        lead_id = lead_override
        if not any(p.item.item_id == lead_id for p in all_features):
            item = next((one for one in edition.pool if one.item_id == lead_id), None)
            forced = (
                select(
                    replace(edition, pool=[item]),
                    coverage=coverage,
                    cut_rule=cut_rule,
                    eligibility=eligibility,
                    bids=bids,
                    words_per_minute=words_per_minute,
                )
                if item is not None
                else []
            )
            if not forced:
                raise EditError(f"lead override {lead_override!r} is not eligible in this edition")
            all_features = [forced[0], *all_features]
    lead = next(p for p in all_features if p.item.item_id == lead_id)
    lead_desk = membership[lead_id]
    weights = {desk: room_weights(edition.desk_rooms.get(desk, "usual")) for desk in reading_desks}
    # Ruling of 22 November: no desk-weight history exists yet, so every day's
    # factor is 1. `room_shares` still clamps a factor when one arrives.
    factors = dict.fromkeys(reading_desks, 1.0)
    shares = room_shares(sitting, weights, factors, lead_desk=lead_desk)
    desk_cap = sitting * 3 // 5
    chosen = [lead]
    spent = dict.fromkeys(desk_ids, 0)
    # A full-article setting can seat one read for the whole sitting; the paper still
    # has to print that item's own headline and line (and every row's). Reserve that
    # price BEFORE seating so the seat cannot consume words the page must print.
    # The auto and preview settings already cap a seat, so they keep their cast.
    if edition.preset.articles == "full":
        row_words = sum(printed_words(item, "notice") for item in edition.pool)
        spent[ROW_RESERVE] = int(floor_quarter(row_words / words_per_minute))
    spent[lead_desk] = read_cost(
        lead.item,
        lead.mode,
        cut=printed_cut(lead.item, lead.mode, cut_rule, words_per_minute, lead=True),
        words_per_minute=words_per_minute,
    )
    for desk in desk_ids:
        budget = min(
            max(0, sitting - sum(spent.values())),
            max(0, min(shares.get(desk, 0), desk_cap) - spent[desk]),
        )
        candidates = [
            i for i in edition.pool if membership[i.item_id] == desk and i.item_id != lead_id
        ]
        selected = select(
            replace(edition, pool=candidates),
            budget=budget,
            fallback=False,
            penalties=variety_penalties(chosen, candidates),
            coverage=coverage,
            cut_rule=cut_rule,
            eligibility=eligibility,
            bids=bids,
            words_per_minute=words_per_minute,
        )
        chosen.extend(selected)
        spent[desk] += sum(
            read_cost(
                p.item,
                p.mode,
                cut=printed_cut(p.item, p.mode, cut_rule, words_per_minute),
                words_per_minute=words_per_minute,
            )
            for p in selected
        )
    remaining = sitting - sum(spent.values())
    # Offer the pool to each desk's next best candidate, one at a time.
    while remaining > 0:
        used = {p.item.item_id for p in chosen}
        offers: list[tuple[str, Placement]] = []
        for desk in reading_desks:
            budget = min(
                remaining,
                max(0, max(desk_cap, shares.get(desk, 0)) - spent[desk]),
            )
            if not budget:
                continue
            pool = [
                i for i in edition.pool if membership[i.item_id] == desk and i.item_id not in used
            ]
            options = select(
                replace(edition, pool=pool),
                budget=budget,
                fallback=False,
                penalties=variety_penalties(chosen, pool),
                coverage=coverage,
                cut_rule=cut_rule,
                eligibility=eligibility,
                bids=bids,
                words_per_minute=words_per_minute,
            )
            if options and (
                options[0].mode != "notice"
                or sum(p.mode == "notice" for p in chosen) < notice_cap(edition)
            ):
                offers.append((desk, options[0]))
        if not offers:
            break
        desk, placement = _best_offer(offers)
        cost = read_cost(
            placement.item,
            placement.mode,
            cut=printed_cut(placement.item, placement.mode, cut_rule, words_per_minute),
            words_per_minute=words_per_minute,
        )
        chosen.append(placement)
        spent[desk] += cost
        remaining -= cost
    return chosen, spent, dict(shares), factors, lead_id


def _extent(
    features: Sequence[Placement],
    pool: Sequence[ItemFacts],
    groups: Sequence[RundownGroup],
    *,
    words_per_minute: int,
) -> Extent:
    """The edition's own minutes, split by how they are spent (design §12.5).

    A featured edition states its features' minutes (`order.totals`). A rundown edition
    has no feature to price, so it states the minutes its rows hold, the way the legacy
    path already does (`plan._rundown_edition`). DK0401 found the desk path stating zero:
    a paper with no features then passed the sitting check by claiming to spend nothing.
    """
    if features:
        sums = totals(features, words_per_minute=words_per_minute)
        return Extent(**sums)
    held = row_minutes(pool, groups)
    return Extent(
        read=held.get("read", 0),
        watch=held.get("watch", 0),
        listen=held.get("listen", 0),
    )


def capped_briefs(
    groups: Sequence[RundownGroup],
    pool: Sequence[ItemFacts],
    membership: Mapping[str, str],
    shares: Mapping[str, int],
    *,
    desk_ids: tuple[str, ...],
    desk_meta: Mapping[str, tuple[str, str]],
) -> tuple[list[RundownGroup], dict[str, list[str]], dict[str, int]]:
    """A briefing desk's briefs, cut to its cap; the rest keyed by the desk that dropped them.

    A briefing is a quick format, so its page is sized by a count and not by the sitting
    (`constants.BRIEFS_PER_DESK`). The cap is the smaller of that constant and the desk's
    share of the minutes: a one-minute brief is what a share buys at the least, so a
    five-minute sitting never lists ten. Returns the groups without the dropped rows, the
    dropped ids by desk, and the cap each briefing desk was held to.
    """
    caps = {
        desk: min(BRIEFS_PER_DESK, max(1, shares.get(desk, 0)))
        for desk in desk_ids
        if desk_meta[desk][1] == "briefing"
    }
    if not caps:
        return list(groups), {}, {}
    listed: Counter[str] = Counter()
    dropped: dict[str, list[str]] = defaultdict(list)
    for group in groups:
        for item_id in group.item_ids:
            desk = membership[item_id]
            if desk not in caps:
                continue
            listed[desk] += 1
            if listed[desk] > caps[desk]:
                dropped[desk].append(item_id)
    removed = {item_id for ids in dropped.values() for item_id in ids}
    kept = [
        group.model_copy(update={"item_ids": [i for i in group.item_ids if i not in removed]})
        for group in groups
    ]
    return [group for group in kept if group.item_ids], dict(dropped), caps


def make_desk_plan(
    edition: Edition,
    *,
    cut_rule: CutRule,
    style: Style,
    words_per_minute: int = 238,
    lead_override: str | None = None,
    eligibility: EligibilityRules | None = None,
) -> EditorialPlan:
    """Build the global partition and its stable desk ownership."""
    from .plan import _feature, _inputs

    desk_ids = style.desk_ids()
    desk_meta = {row.id: (row.name, row.format) for row in style.desks}
    reading_desks = tuple(row.id for row in style.desks if style.formats[row.format].costs_minutes)

    if edition.source_desks is None:
        raise ValueError("desk plans require an explicit source mapping")
    if not edition.pool:
        # The same refusal as the legacy path's empty rundown: nothing to print, no edition.
        raise EditError("no item in this pool can be printed: there is no edition to make")
    # One story prints once: the pool is cut before any desk decides, so a repeat cannot
    # split across a feature and a row, or across two desks (`editor.dedup`). The plan
    # still accounts for the merged item, on its desk's "N more" line.
    cut, merged = without_repeats(edition.pool)
    prepared = prepare(cut, day=edition.date)
    selection = replace(edition, pool=cut)
    matches = {
        item.item_id: desk_for(item, edition.source_desks, cut_rule, style) for item in edition.pool
    }
    membership = {item_id: match[0] for item_id, match in matches.items()}
    # Only principals reach the selector: one score and one print for each story. The
    # covered signal is passed with them and spent once, on that principal.
    features, spent, shares, factors, lead = _select_desks(
        replace(selection, pool=list(prepared.principals)),
        membership,
        cut_rule=cut_rule,
        words_per_minute=words_per_minute,
        coverage=prepared.coverage,
        desk_ids=desk_ids,
        desk_meta=desk_meta,
        reading_desks=reading_desks,
        bids=style.bid_terms.priced(),
        lead_override=lead_override,
        eligibility=eligibility,
    )
    feature_ids = [placement.item.item_id for placement in features]
    also_by_feature, whole_stories, story_more = prepared.lines_for(feature_ids)
    also_ids = {line.item_id for lines in also_by_feature.values() for line in lines}
    consumed = {
        line.item_id for story in prepared.stories for line in prepared.lines[story.principal_id]
    }
    kept_pool = [item for item in cut if item.item_id not in consumed]
    coming = coming_up_items(kept_pool, features, selection)
    order = reading_order(features, lead) if lead else []
    pairs = []
    for desk in desk_ids:
        desk_pool = [item for item in kept_pool if membership[item.item_id] == desk]
        desk_features = [p for p in features if membership[p.item.item_id] == desk]
        desk_order = [item_id for item_id in order if membership[item_id] == desk]
        pairs.extend(pairings(desk_features, desk_order, desk_pool, coming, selection))
    full = rundown(kept_pool, features, pairs, coming)
    groups, raw_more = capped_rows(
        full,
        kept_pool,
        selection,
        cap=RUNDOWN_ROWS,
        eligibility=eligibility,
        bids=style.bid_terms.priced(),
    )
    groups, dropped_briefs, brief_caps = capped_briefs(
        groups, kept_pool, membership, shares, desk_ids=desk_ids, desk_meta=desk_meta
    )
    by_id = {item.item_id: item for item in edition.pool}
    # A listing desk prints its own rows (the agenda's week), which neither the selector nor the
    # rundown cap chose: an event costs no minutes and is not the day's reading, so it earns no
    # weight and the cap of 18 rows sends all 60 of a live Tuesday to More.
    listing = listing_rows(
        style,
        edition,
        pool=kept_pool,
        membership=membership,
        desk_ids=desk_ids,
        desk_meta=desk_meta,
    )
    listed = [item_id for ids in listing.values() for item_id in ids]
    groups = _with_listing(groups, full, listed)
    # A listing desk prints the dates its window holds and no others: an event before the
    # edition's day, one past the window, or one that states no time at all is a line in More,
    # where the reader still meets it. Without this, a quiet day lets the rundown keep a past
    # event and the agenda prints it under a day head of its own.
    listed_ids = set(listed)
    listing_desks = {
        desk for desk, meta in desk_meta.items() if _listing_spec(style, meta) is not None
    }
    stray = [
        item_id
        for group in groups
        for item_id in group.item_ids
        if membership.get(item_id) in listing_desks and item_id not in listed_ids
    ]
    if stray:
        left = set(stray)
        groups = [
            group.model_copy(
                update={"item_ids": [one for one in group.item_ids if one not in left]}
            )
            for group in groups
        ]
        groups = [group for group in groups if group.item_ids]
    row_ids = [item_id for group in groups for item_id in group.item_ids]
    paired_ids = [item_id for pair in pairs for item_id in pair.item_ids]
    printed_ids = set(row_ids + paired_ids + coming + feature_ids + list(also_ids))
    remainder: dict[tuple[str, str], list[str]] = defaultdict(list)
    for item_id in stray:
        remainder[(membership[item_id], by_id[item_id].source_id)].append(item_id)
    for entry in raw_more:
        for item_id in entry.item_ids:
            if item_id in listed_ids:
                continue
            remainder[(membership[item_id], entry.source_id)].append(item_id)
    # A brief the cap dropped is still reachable: it counts on its own desk's "N more" line.
    for desk, ids in dropped_briefs.items():
        for item_id in ids:
            if item_id in listed_ids:
                continue
            remainder[(desk, by_id[item_id].source_id)].append(item_id)
    # So does a story the source sent twice: the paper prints it once, and the second print
    # is counted where every item the page had no room for is counted.
    for item_id in merged:
        if item_id in listed_ids:
            continue
        remainder[(membership[item_id], by_id[item_id].source_id)].append(item_id)
    # Members a principal cannot set (the fourth and later, or every member of a story the
    # paper did not feature) stay reachable on their own desk's More line. A member that
    # prints under its principal is already counted there and never appears here.
    counted = {item_id for ids in remainder.values() for item_id in ids}
    for item_id in sorted(story_more):
        if item_id in printed_ids or item_id in counted or item_id in listed_ids:
            continue
        remainder[(membership[item_id], by_id[item_id].source_id)].append(item_id)
    more = [
        RundownMore(
            desk_id=desk,
            source_id=source,
            source_name=by_id[ids[0]].outlet or by_id[ids[0]].creator.name,
            count=len(ids),
            item_ids=ids,
        )
        for (desk, source), ids in remainder.items()
    ]
    more.extend(
        RundownMore(source_id=source, source_name=name, count=count, capped_count=count)
        for source, (name, count) in edition.capped_sources.items()
        if count > 0
    )
    # An ALSO member belongs to its principal's print, not to its source desk's rows.
    # Leaving it in a desk's items makes the flow set it again as a row (once.foreign), so
    # the partition names it once, on the feature's ALSO line, and nowhere else.
    owned = printed_ids - also_ids
    left_by_desk: dict[str, list[str]] = defaultdict(list)
    for item in edition.pool:
        if (item.item_id not in owned and item.item_id not in also_ids) or item.item_id in merged:
            left_by_desk[membership[item.item_id]].append(item.item_id)
    # One cut per full feature, decided before the ledger prices it: the estimate must price
    # the words the page prints, not the source's whole body (owner, 30 November 2026). The
    # same mapping sets each feature's own cut below, so `_with_direction` finds it decided
    # and the head, the ledger and the page cannot state two lengths.
    cuts = {
        placement.item.item_id: printed_cut(
            placement.item,
            placement.mode,
            cut_rule,
            words_per_minute,
            lead=placement.item.item_id == lead,
        )
        for placement in features
    }
    # Every figure a desk states about its minutes prices the same cut: a desk's seat, its
    # room line, the feature's own cut and the ledger all read `cuts`, so the paper cannot
    # print one length over the words and another in the index (owner, 30 November 2026).
    printed_by_desk = {
        desk: sum(
            printed_cost(p.item, p.mode, words_per_minute, cut=cuts[p.item.item_id])
            for p in features
            if membership[p.item.item_id] == desk
        )
        for desk in desk_ids
    }
    sitting = SITTING_MINUTES[edition.preset.time]
    desks = []
    for desk in desk_ids:
        own = [
            item.item_id
            for item in edition.pool
            if item.item_id in owned and membership[item.item_id] == desk
        ]
        # A listing desk's own rows lead: the plan states them in the order its group fact gives.
        listed_here = listing.get(desk, [])
        items = [*listed_here, *(one for one in own if one not in listed_here)]
        empty = None if items else ("no_room" if desk in membership.values() else "no_new_items")
        usual = shares.get(desk, 0)
        factor = factors.get(desk, 1.0)
        reasons = [
            Reason(
                kind="room",
                code="usual",
                params={
                    "factor": factor,
                    "usual": usual,
                    "given": usual,
                    "weight": room_weights(edition.desk_rooms.get(desk, "usual")),
                },
            )
        ]
        if lead in items:
            reasons.append(Reason(kind="room", code="lead"))
        if factor > 1:
            reasons.append(Reason(kind="room", code="heavy_day"))
        elif factor < 1:
            reasons.append(Reason(kind="room", code="quiet_day"))
        if spent[desk] > usual:
            reasons.append(
                Reason(
                    kind="room",
                    code="pooled",
                    params={"minutes": spent[desk] - usual},
                )
            )
        if empty:
            reasons.append(Reason(kind="desk", code=empty))
        if spec := _listing_spec(style, desk_meta[desk]):
            # A listing states the window it reached and how much of the desk's own material
            # stands inside it; what did not stays in More, where the reader still meets it.
            claimed = sum(1 for item in edition.pool if membership.get(item.item_id) == desk)
            reasons.append(
                Reason(
                    kind="desk",
                    code="desk.listing",
                    params={
                        "days": spec.listing_days or 0,
                        "printed": len(listed_here),
                        "claimed": claimed,
                        "untimed": untimed_listings(
                            spec,
                            [item for item in edition.pool if membership.get(item.item_id) == desk],
                        ),
                    },
                )
            )
        if dropped_briefs.get(desk):
            reasons.append(Reason(kind="desk", code="brief_cap", params={"cap": brief_caps[desk]}))
        merged_here = sorted(item_id for item_id in merged if membership[item_id] == desk)
        if merged_here:
            # The merge is the editor's, not the desk's, and it says what it did: the rule that
            # made it and the item that stands for the story (the first one the reader would
            # have met). A reader who disagrees can undo it from the reason alone.
            reasons.append(
                Reason(
                    kind="editor",
                    code="duplicate",
                    params={
                        "count": len(merged_here),
                        "rule": ",".join(
                            sorted({merge_rule(by_id[item_id]) for item_id in merged_here})
                        ),
                        "kept": ",".join(sorted({merged[item_id] for item_id in merged_here})),
                    },
                )
            )
        name, fmt = desk_meta[desk]
        # The form states where a row id lands: a briefing's briefs, or a desk's rows.
        briefs = style.formats[fmt].list_form == "briefs"
        owned_rows = [i for i in row_ids if i in items]
        rest = [one for one in owned_rows if one not in listed_here]
        rows = [] if briefs else [*listed_here, *rest]
        desks.append(
            DeskPlan(
                desk_id=desk,
                name=name,
                format=fmt,
                item_ids=items,
                lead=lead if lead in items else None,
                features=[p.item.item_id for p in features if p.item.item_id in items],
                briefs=owned_rows if briefs else [],
                rows=rows,
                usual_minutes=usual,
                given_minutes=printed_by_desk[desk],
                reasons=reasons,
                empty=empty,
            )
        )
    extent = _extent(
        features,
        edition.pool,
        groups,
        words_per_minute=words_per_minute,
    )
    # Every printed item owns words: the feature's own body in its mode, and each row's
    # headline and line. The ledger prices that set once; no second feature-only sum is
    # allowed to become the edition's figure.
    printed: dict[str, Mode] = {p.item.item_id: p.mode for p in features}
    # A briefing, a watch grid, an agenda and a digest print even their features as
    # rows. Only a lead or a feature desk sets the article's body, so the estimate
    # prices the shape the paper will print, never the selector's unfulfilled mode.
    desk_format = {desk.desk_id: desk.format for desk in desks}
    for placement in features:
        if (
            placement.item.item_id != lead
            and desk_format.get(membership[placement.item.item_id]) != "feature"
        ):
            printed[placement.item.item_id] = "notice"
    for item_id in owned:
        if item_id not in printed:
            printed[item_id] = "notice"
    ledger = build_ledger(
        sitting=sitting,
        words_per_minute=words_per_minute,
        modes={p.item.item_id: p.mode for p in features},
        printed=printed,
        pool=edition.pool,
        desks=desks,
        room=shares,
        left=left_by_desk,
        extent=extent,
        counts={"features": len(features), "rundown": len(row_ids)},
        cuts=cuts,
        watch=extent.watch,
        listen=extent.listen,
        also=whole_stories,
    )
    return EditorialPlan(
        schema_version=SCHEMA_VERSION,
        edition_id=edition.edition_id,
        date=edition.date,
        label=edition.label,
        inputs=_inputs(edition),
        kind="edition" if features else "rundown",
        lead=lead,
        features=[
            _feature(
                p,
                also_by_feature.get(p.item.item_id, ()),
                max(0, len(whole_stories.get(p.item.item_id, ())) - ALSO_PRINT_LIMIT),
                cut=cuts.get(p.item.item_id),
            )
            for p in by_weight(features)
        ],
        order=order,
        pairings=pairs,
        rundown=groups,
        rundown_more=more,
        coming_up=coming,
        rundown_reasons=row_reasons(edition, groups, eligibility),
        desks=desks,
        desk_reasons={i: match[1] for i, match in matches.items()},
        extent=extent.model_copy(update={"read": ledger.number("edition.read").value}),
        counts=Counts(features=len(features), rundown=len(row_ids)),
        ledger=ledger.contract(),
    )
