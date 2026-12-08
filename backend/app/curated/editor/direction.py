"""The edition's one art direction: four bold moves, decided once, from facts.

`build_direction(plan, facts)` is the editor's whole surface for art (ADR-0088 amendment 11
§1): it reads a finished plan and the facts, and returns one `ArtMove` per code in
`ART_ORDER`, on or off, with the numbers the decision rested on. A refusal is a decision, so
a quiet day states why it is quiet instead of hiding it.

A fifth bold move is one new `ArtMoveCode`, one row in `ART_ORDER` and one EARN function here;
flow reads the record in one place and the critic judges it in one place (§8).

Owner decision 23 is CRAFT, not a bold move: every long article the paper prints is paced
from inside (`long_reads`), and its per-item reason is `art.long_read` on the feature itself,
never an `ArtMove` (the review of 23 November). The four moves above stay four.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import pairwise

from app.curated.contracts.common import JsonScalar, Mode, Reason
from app.curated.contracts.editorial import (
    ArtDirection,
    ArtMove,
    ArtMoveCode,
    EditorialPlan,
    Feature,
    TextRun,
)
from app.curated.contracts.facts import ItemFacts, Picture, can_dominate
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.form_route import RouteSelection
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style
from app.curated.facts.pictures import safe_crop
from app.curated.facts.quotables import QUOTE_MAX_WORDS, QUOTE_MIN_WORDS

from .form_direction import build_forms, printed_items
from .longread import body_words, is_commerce
from .route import RouteDecision, fallback_reason, shape_has_route
from .route import held_by as route_held_by

#: The order the moves are stated in, so two editions' records diff line by line (§1, §6e).
ART_ORDER: tuple[ArtMoveCode, ...] = (
    "poster_cover",
    "day_accent",
    "breathing_page",
    "quote_spread",
)

#: The poster plate's own aspect: the A4 frame's 794 x 1123 px (§2a.4).
PLATE_ASPECT = 794 / 1123

#: How far the lead must out-score the second feature to earn a poster cover (§2a.1).
POSTER_MARGIN = 1.35
#: The landscape limit below which a still leaves no room for the poster headline (§2a.3).
POSTER_MIN_ASPECT = 1.2
#: The least of itself a picture may lose to a full-bleed plate before it is not the lead's
#: picture any more (§2a.4).
POSTER_MIN_CROP = 0.40
#: The items two consecutive sections must each print to be a wall of rows worth air (§2c).
DENSE_SECTION_ITEMS = 8
#: The words a run of printed full articles sets before the paper owes the reader a rest.
#: 2,600 is about three and a half A4 pages at the paper's own measure: below that the run
#: already has title breaks, and a rest between them would be air for its own sake (§2c).
TEXT_RUN_WORDS = 2600
#: A run is at least two articles: one article is a piece, not a wall (§2c).
TEXT_RUN_ARTICLES = 2
#: The pull-quote window (`QUOTE_MIN_WORDS`, `QUOTE_MAX_WORDS`) lives in `facts.quotables`,
#: where the candidates are measured against it, and this module reads it from there.


# --- The record --------------------------------------------------------------------------


def build_direction(
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    *,
    print_safe: bool = False,
    run: TextRun | None = None,
    style: Style | None = None,
    route_override: RouteDecision | None = None,
    routes: Sequence[RouteDecision] = (),
    held: Mapping[str, Sequence[str]] | None = None,
) -> ArtDirection:
    """The edition's one record: one decision per move, built once from the plan and facts.

    `print_safe` is the one print switch (§4). A printed composition states it, and then
    every move is off with its `_print` reason: one value, four moves, no per-move flag. The
    screen's record is never edited; the caller asks for the composition it wants. A style,
    when the caller has one, adds the form records in the same one build (amendment 15). A
    `route_override` is the style-order seed the plan maker supplies; this record stamps the
    route it is given and never chooses between matching routes. The one judge chooses a
    candidate from the whole plan set (amendment 23). `routes` is every desk's seed: the
    incumbent leads and each desk states its own form, so a paper of several departments
    composes and marks each desk on its own pages (D21, amendment 35's consequence).
    """
    run = run or text_run(plan, facts)
    form, form_item = printable_form(run, facts)
    moves = [
        earn_poster_cover(plan.lead, plan.features, facts),
        earn_day_accent(facts.get(plan.lead) if plan.lead is not None else None),
        earn_breathing_page(
            sections(plan),
            rundown=plan.kind == "rundown",
            run=run,
            form=form,
            form_item=form_item,
            facts=facts,
        ),
        earn_quote_spread(
            plan.order,
            lead=plan.lead,
            modes={feature.item_id: feature.mode for feature in plan.features},
            facts=facts,
        ),
    ]
    if print_safe:
        moves = [_print_move(move.code) for move in moves]
    decision = None
    forms: tuple[FormDirection, ...] = ()
    selections: tuple[RouteSelection, ...] = ()
    fallback: Reason | None = None
    if style is not None:
        items, entries = printed_items(plan, facts)
        decision = route_override
        # The incumbent leads and every other desk follows it: one form and one stated
        # selection per desk, so each desk composes and marks its own pages (D21).
        seen: set[str] = set()
        ordered: list[RouteDecision] = []
        for seed in (*([route_override] if route_override is not None else ()), *routes):
            if seed.route.route_id in seen:
                continue
            seen.add(seed.route.route_id)
            ordered.append(seed)
        forms = build_forms(ordered, items, entries, style)
        selections = tuple(seed.selection for seed in ordered)
        fallback = fallback_reason(
            items,
            style=style,
            routed=shape_has_route(items, style) and decision is None,
            held_by=(
                None
                if decision is not None or not items
                else route_held_by(str(items[0].shape), items, held)
            ),
        )
    return ArtDirection(
        moves=moves,
        print_safe=print_safe,
        forms=forms,
        route=decision.selection if decision is not None else None,
        routes=selections,
        fallback=fallback,
    )


def _move(code: ArtMoveCode, on: bool, params: dict[str, JsonScalar]) -> ArtMove:
    """One move and the reason that states its state: made, or refused with the same values."""
    suffix = "" if on else "_refused"
    return ArtMove(
        code=code,
        on=on,
        params=params,
        reason=Reason(kind="art", code=f"art.{code}{suffix}", params=params),
    )


def _refuse_commerce(code: ArtMoveCode, item_id: str) -> ArtMove:
    """The one commerce refusal every art move shares (owner decision 24).

    A commerce or Offer-like item is refused by EVERY move and by the long-read craft, with
    one reason family and one code, `art.commerce`, so the reader sees a single rule rather
    than one exception per move. Callers state which item the move was about; the predicate
    and the refusal are each written once.
    """
    params: dict[str, JsonScalar] = {"why": "commerce", "item_id": item_id}
    # The move states what it measured; the shared sentence reads no number, so the reason
    # carries none and every move's commerce refusal prints the same one line.
    return ArtMove(
        code=code,
        on=False,
        params=params,
        reason=Reason(kind="art", code="art.commerce", params={}),
    )


def _print_move(code: ArtMoveCode) -> ArtMove:
    """A move as the printed composition states it: off, and why (§4, §7)."""
    params: dict[str, JsonScalar] = {"why": "print_safe"}
    return ArtMove(
        code=code,
        on=False,
        params=params,
        reason=Reason(kind="art", code=f"art.{code}_print", params=params),
    )


# --- poster_cover (§2a) --------------------------------------------------------------------


def earn_poster_cover(
    lead: str | None, features: Sequence[Feature], facts: Mapping[str, ItemFacts]
) -> ArtMove:
    """The lead's margin, its picture, its shape and its crop: four facts, then a reason."""
    chosen = next((feature for feature in features if feature.item_id == lead), None)
    item = facts.get(lead) if lead is not None else None
    if chosen is None or item is None:
        return _move("poster_cover", False, {"why": "no_lead"})
    if is_commerce(item):
        return _refuse_commerce("poster_cover", item.item_id)
    second = max(
        (feature for feature in features if feature.item_id != lead),
        key=lambda feature: feature.weight,
        default=None,
    )
    # A lead with no second feature leads unopposed: its margin is its own weight over the
    # unit weight, because a denominator of zero states no competitor rather than infinity.
    runner_up = second.weight if second is not None and second.weight else 1
    margin = round(chosen.weight / runner_up, 2)
    params: dict[str, JsonScalar] = {
        "lead": chosen.weight,
        "second": second.weight if second is not None else 0,
        "margin": margin,
    }
    if margin < POSTER_MARGIN:
        return _move("poster_cover", False, params | {"why": "margin"})
    picture = item.picture
    params["dominate"] = picture is not None and can_dominate(picture)
    if picture is None or not params["dominate"]:
        return _move("poster_cover", False, params | {"why": "picture"})
    aspect = picture_aspect(picture)
    if aspect is None:
        return _move("poster_cover", False, params | {"why": "aspect"})
    params["aspect"] = round(aspect, 3)
    if aspect < POSTER_MIN_ASPECT:
        return _move("poster_cover", False, params | {"why": "aspect"})
    share = crop_share(picture)
    if share is None:
        return _move("poster_cover", False, params | {"why": "crop"})
    params["crop"] = round(share, 3)
    if share < POSTER_MIN_CROP:
        return _move("poster_cover", False, params | {"why": "crop"})
    return _move("poster_cover", True, params)


def picture_aspect(picture: Picture) -> float | None:
    """A picture's width-to-height ratio, from its pixels when measured, else its stated shape.

    A picture that states neither has no shape the paper may reason about, and answers None:
    the record then refuses the poster instead of inventing a proportion for it.
    """
    capacity = of(picture).capacity
    if capacity.px_w and capacity.px_h:
        return capacity.px_w / capacity.px_h
    if capacity.aspect_label:
        wide, _, tall = capacity.aspect_label.partition(":")
        if wide.isdigit() and tall.isdigit() and int(tall):
            return int(wide) / int(tall)
    return None


def crop_share(picture: Picture, plate: float = PLATE_ASPECT) -> float | None:
    """The share of a picture a full-bleed plate keeps, or None when its shape is unknown.

    The plate is the frame's own aspect, and the box `safe_crop` states keeps a share that
    depends on the picture's shape alone: the smaller side over the larger. A measured
    picture is read through `safe_crop` itself, so the record and the crop cannot disagree.
    """
    capacity = of(picture).capacity
    if capacity.px_w and capacity.px_h:
        x0, y0, x1, y1 = safe_crop(picture, plate)
        return (x1 - x0) * (y1 - y0)
    aspect = picture_aspect(picture)
    if aspect is None:
        return None
    return min(aspect, plate) / max(aspect, plate)


# --- day_accent (§2b) ----------------------------------------------------------------------


def earn_day_accent(lead: ItemFacts | None) -> ArtMove:
    """The lead's one colour, solved until it clears 4.5:1 on both of the Look's grounds.

    Nothing produces `ItemFacts.lead_colour` yet (amendment 11 Context), so every edition is
    refused with `no_colour` and the screen keeps the Look's own accent: the paper looks
    exactly as it looks now until a producer lands. When it does, the solve is `muted_ink`'s
    walk towards the Look's ink on the paper and its chalk on the stock, and both solved
    values must differ from the Look's own (`same_as_look`), or the move changes no pixel.
    That step needs the resolved `Look`, which the editor does not read (design §7.1), so
    phase 2 decides whether the solve lands here or in flow, where `palette` is.
    """
    if lead is not None and is_commerce(lead):
        return _refuse_commerce("day_accent", lead.item_id)
    colour = lead.lead_colour if lead is not None else None
    if colour is None:
        return _move("day_accent", False, {"why": "no_colour"})
    return _move("day_accent", False, {"why": "no_look", "colour": colour})


# --- breathing_page (§2c) ------------------------------------------------------------------


def sections(plan: EditorialPlan) -> list[tuple[str, int]]:
    """The edition's print sections in order, and how many items each of them prints.

    A desk edition's sections are its desks, in the order `editor.desk_plan` states them and
    `flow/deskflow.py` pours them; a plan without desks prints its rundown groups. An item a
    section only lists as still to come is not printed by it, so it is not counted here.
    """
    if plan.desks:
        return [
            (desk.desk_id, len(desk.features) + len(desk.briefs) + len(desk.rows))
            for desk in plan.desks
        ]
    return [(group.group_id, len(group.features) + len(group.item_ids)) for group in plan.rundown]


def earn_breathing_page(
    counts: Sequence[tuple[str, int]],
    *,
    rundown: bool = False,
    run: TextRun | None = None,
    form: str | None = None,
    form_item: str | None = None,
    facts: Mapping[str, ItemFacts] | None = None,
) -> ArtMove:
    """A wall of rows, or a long text run, earns the edition one page of air (§2c).

    Two consecutive sections that each print 8 items or more are a dense run. Failing that,
    a run of consecutive printed full articles that sets `TEXT_RUN_WORDS` or more is the
    other wall: one title break every five pages is not a rest, and Judge1 met exactly that
    on the live day (a4 p05-09). The row test is answered first, so the record states one
    cause, `because`, and the numbers that cause rested on.

    A refusal states the densest consecutive pair and the longest run, so the reader can see
    how far the day was from earning the page. A rundown edition is one wall by the owner's
    decision of 16 November (§8.0): it has no second section to breathe between, and it says
    that.
    """
    if rundown:
        return _move("breathing_page", False, {"why": "rundown"})
    densest: tuple[str, int, int] | None = None
    for (slot, count), (_next_slot, following) in pairwise(counts):
        if densest is None or min(count, following) > min(densest[1], densest[2]):
            densest = (slot, count, following)
        if count >= DENSE_SECTION_ITEMS and following >= DENSE_SECTION_ITEMS:
            return _move(
                "breathing_page",
                True,
                {"because": "rows", "slot": slot, "before": count, "after": following},
            )
    if run is not None and run.articles >= TEXT_RUN_ARTICLES and run.words >= TEXT_RUN_WORDS:
        if form is None:
            # Decision 17: a move is earned only when a printable form exists. "Earned but
            # invisible" is a defect, so the wall states why the paper cannot break it.
            return _move(
                "breathing_page",
                False,
                {
                    "why": "no_printable_form",
                    "slot": run.first or "",
                    "articles": run.articles,
                    "words": run.words,
                },
            )
        if (
            form_item is not None
            and facts is not None
            and form_item in facts
            and is_commerce(facts[form_item])
        ):
            return _refuse_commerce("breathing_page", form_item)
        return _move(
            "breathing_page",
            True,
            {
                "because": "text_run",
                "slot": run.first or "",
                "articles": run.articles,
                "words": run.words,
                "form": form,
            },
        )
    params: dict[str, JsonScalar] = {
        "why": "no_dense_run",
        "run_articles": run.articles if run is not None else 0,
        "run_words": run.words if run is not None else 0,
        "need_words": TEXT_RUN_WORDS,
    }
    if densest is not None:
        slot, count, following = densest
        params |= {"slot": slot, "before": count, "after": following}
    return _move("breathing_page", False, params)


def text_run(plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> TextRun | None:
    """The longest run of consecutive printed full articles in reading order, or None.

    Only a reader who meets one article title after another feels a wall, so the run counts
    the paper's own printed order, not the editor's weights. The lead is not in it: the lead
    already owns the cover and its own air, and a rest right after the opening is not a rest.
    An item the plan does not print, or prints in any mode other than full, ends the run.
    """
    modes = {feature.item_id: feature.mode for feature in plan.features}
    best: TextRun | None = None
    run: list[tuple[str, int]] = []

    def close() -> None:
        nonlocal best
        if not run:
            return
        candidate = TextRun(
            articles=len(run),
            words=sum(words for _id, words in run),
            first=run[0][0],
            last=run[-1][0],
            ids=tuple(item_id for item_id, _words in run),
        )
        if best is None or (candidate.articles, candidate.words) > (best.articles, best.words):
            best = candidate
        run.clear()

    for item_id in plan.order:
        item = facts.get(item_id)
        if item is None or item_id == plan.lead:
            close()
            continue
        if modes.get(item_id) == "full" and item.text_extent == "full":
            run.append((item_id, body_words(item)))
        else:
            close()
    close()
    return best


def printable_form(
    run: TextRun | None, facts: Mapping[str, ItemFacts]
) -> tuple[str | None, str | None]:
    """Which form the rest can print, from facts alone, and the item it comes from.

    Decision 17: the editor decides that a printable form exists, before flow chooses what
    to print. The order is flow's order, so the two cannot disagree: a quote block inside
    the pull-quote window, then the run's next article's own head (a feature opener). The
    item id lets the caller refuse the move when the form's own article is commerce
    (owner decision 24), so the guard reads one item and not the whole run.

    A run's dominant still is NOT a form: every run item prints, and an article prints its
    own lead picture, so that still is already on the paper and the rest may not show a file
    twice (the owner's review, 23 Nov). A still is only a rest's plate when the paper has not
    printed it, which is a flow fact (`printed_files`), never a fact the editor holds.
    """
    if run is None:
        return None, None
    for item_id in run.ids:
        item = facts.get(item_id)
        if item is None:
            continue
        for block in item.body:
            if block.kind != "quote":
                continue
            words = block.words if block.words is not None else len(block.text.split())
            if QUOTE_MIN_WORDS <= words <= QUOTE_MAX_WORDS:
                return "quote", item_id
    if len(run.ids) > 1:
        opener = facts.get(run.ids[1])
        if opener is not None and opener.title.strip():
            return "opener", opener.item_id
    return None, None


# --- quote_spread (§2d) --------------------------------------------------------------------


def earn_quote_spread(
    order: Sequence[str],
    *,
    lead: str | None,
    modes: Mapping[str, Mode],
    facts: Mapping[str, ItemFacts],
) -> ArtMove:
    """The first full article, not the lead, whose own quote sets in three to six lines.

    Reading order decides, so the record is deterministic. The lead's own quote is recorded
    with `why: "lead"`: a quote spread never takes the lead, and the refusal says so (§9).
    """
    lead_words: int | None = None
    first: tuple[str, int | None] | None = None
    for item_id in order:
        item = facts.get(item_id)
        if item is None:
            continue
        words = quote_words(item)
        why = _spread_refusal(item, modes.get(item_id), words)
        if item_id == lead:
            lead_words = words if why in (None, "words") else None
            continue
        if why is None and words is not None:
            if is_commerce(item):
                return _refuse_commerce("quote_spread", item_id)
            return _move("quote_spread", True, {"item_id": item_id, "words": words})
        if why is not None and first is None:
            first = (why, words)
    if lead_words is not None:
        return _move("quote_spread", False, {"why": "lead", "words": lead_words})
    if first is None:
        return _move("quote_spread", False, {"why": "no_feature"})
    why, words = first
    params: dict[str, JsonScalar] = {"why": why}
    if words is not None:
        params["words"] = words
    return _move("quote_spread", False, params)


def _spread_refusal(item: ItemFacts, mode: Mode | None, words: int | None) -> str | None:
    """Why this article does not hold a quote spread, or None when it does (§2d)."""
    if mode != "full":
        return "mode"
    if item.text_extent != "full":
        return "extent"
    if words is None:
        return "no_quote"
    if not QUOTE_MIN_WORDS <= words <= QUOTE_MAX_WORDS:
        return "words"
    return None


def quote_words(item: ItemFacts) -> int | None:
    """The words of the article's first quote block, as facts state or count them."""
    for block in item.body:
        if block.kind != "quote":
            continue
        if block.words is not None:
            return block.words
        return len(block.text.split())
    return None
