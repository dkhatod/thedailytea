"""A page's end: the mark a cut story closes on, and the hole a page leaves there.

Two jobs, one place, because they are the same question asked of the same page: "what does the
material put at the end?" (owner, D138/D162; ADR-0121's negotiation lands here next).

`mark_cut_stories` runs after the pour, on the composed pages, so the mark cannot be lost by a
later pass: the printed end is the authority (`PrintedBody`), not the builder's request.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.page_plan import (
    EndMark,
    Page,
    PagePlan,
    Primitive,
    PrimitiveRef,
    TextLine,
)
from app.curated.contracts.style import Style

from .band import FOOT_AIR_PX, KICKER_AIR_PX, BandChoice, choose_band, form_reason
from .page_offers import balance_last_spread, designed_air, own_picture, own_picture_reason
from .page_side_offer import side_picture


def look(style: Style, depth: str = "") -> EndMark | None:
    """The shape's end-mark look: size, gap, shape and ink, all style data (owner, D162)."""
    shape = style.pages.shape(depth or style.pages.default_shape)
    return shape.end_mark


def continuing_reads(plan: EditorialPlan, printed: Mapping[str, object]) -> set[str]:
    """Every story the paper prints in part: its at_break cut holds the rest for More.

    The mark and the coda close a read that continues, whether the frame shortened the editor's
    cut or printed all of it (owner, D138/D170): the reader always learns the story goes on.
    """
    found: set[str] = set()
    for feature in plan.features:
        cut = feature.cut
        if cut is None or cut.kind != "at_break" or feature.item_id not in printed:
            continue
        found.add(feature.item_id)
    return found


def printed_cut_ends(paper: PagePlan) -> dict[str, int]:
    """The words one composed frame decided, per cut story: each body's printed end block.

    The print frame composes first and states what every later frame lays out (ruling D134:
    "the print frame decides the words; every later frame lays out the same words"). It is the
    same number `PrintedBody.end_block` records, so the reader, the critic and the next frame
    read one figure.
    """
    return {item_id: body.end_block for item_id, body in paper.printed_bodies.items()}


def mark_cut_stories(paper: PagePlan, plan: EditorialPlan, style: Style) -> PagePlan:
    """Put the story's end mark on the last line of every read the paper prints in part.

    The mark is a field of the last body primitive, never an item of its own: the pour cannot
    take the words and leave the mark, and a column that is exactly full still prints it.
    """
    mark = look(style, plan.inputs.preset.time)
    if mark is None:
        return paper
    cut = continuing_reads(plan, paper.printed_bodies)
    if not cut:
        return paper
    # The story closes on ONE page: the last page its own paragraphs print on.
    closing: dict[str, int] = {}
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.item_id in cut and (primitive.group_id or "").startswith("body:"):
                closing[primitive.item_id] = page.n
    pages: list[Page] = []
    for page in paper.pages:
        primitives = list(page.primitives)
        last: int | None = None
        for index, primitive in enumerate(primitives):
            if (
                primitive.type == "text"
                and primitive.item_id in cut
                and closing.get(primitive.item_id) == page.n
                and (primitive.group_id or "").startswith("body:")
            ):
                last = index
        if last is not None:
            primitives[last] = _closed(primitives[last], mark)
        pages.append(page.model_copy(update={"primitives": primitives}))
    return paper.model_copy(update={"pages": pages})


def _closed(primitive: Primitive, mark: EndMark) -> Primitive:
    """One primitive with the mark on its last line."""
    return primitive.model_copy(update={"end_mark": mark})


# --------------------------------------------------------------------------- the read's close
#: The furniture a read always closes with (owner, D138/D170). One coda line, set as furniture.


def blurb_of(item: object, min_chars: int) -> str:
    """The story's own clean summary, when it is long enough to print (D170/D172).

    The facts layer already chose the one line a row prints (`facts.brief`, else `deck`), and
    cleaned the source's chrome out of it; a video with no deck falls back to its own first
    paragraph. A story with no such line of `min_chars` cannot bid: the band never slots in a
    headline with nothing under it (owner, D183's 'not ad-like' rule).
    """
    from .row import echoes_title

    title = str(getattr(item, "title", "") or "")
    summary = (getattr(item, "brief", None) or getattr(item, "deck", None) or "").strip()
    if len(summary) >= min_chars and not echoes_title(summary, title):
        return summary
    for block in getattr(item, "body", ()):
        if getattr(block, "kind", "") != "paragraph":
            continue
        text = (getattr(block, "text", "") or "").strip()
        if len(text) >= min_chars and not echoes_title(text, title):
            return text
    return ""


#: The blurb predicate's own version. Bump it when `blurb_of`'s rule changes (its threshold is
#: read from `row.TITLE_ECHO` into every key), so a cached verdict can never outlive its rule.
BLURB_POLICY = 1


def _blurb_key(item: object, min_chars: int) -> bytes:
    """The content one blurb verdict depends on, as a digest.

    A verdict is a reading of the item's own material: its title, the brief-or-deck line the
    facts chose (brief first, deck second, exactly as `blurb_of` reads it), every paragraph in
    its own order, the style's `min_blurb_chars`, and the two policy numbers. A copied or
    re-measured item with the same version but other words therefore earns a different key.

    Each field is length-prefixed before it enters the digest. A `\\x00`-joined key would read
    `title="AA\\x00BB"` and `title="AA", brief="BB\\x00"` as one material, and one paragraph
    holding a break as the two the author wrote around it: two items, one verdict.
    """
    from .row import TITLE_ECHO

    digest = hashlib.sha256()
    fields = [
        f"{BLURB_POLICY}:{TITLE_ECHO!r}",
        str(getattr(item, "title", "") or ""),
        (getattr(item, "brief", None) or getattr(item, "deck", None) or "").strip(),
    ]
    fields.extend(
        (getattr(block, "text", "") or "").strip()
        for block in getattr(item, "body", ())
        if getattr(block, "kind", "") == "paragraph"
    )
    for part in fields:
        encoded = part.encode()
        digest.update(len(encoded).to_bytes(8, "big"))
        digest.update(encoded)
    digest.update(min_chars.to_bytes(8, "big"))
    return digest.digest()


@dataclass
class MoreWords:
    """One compose's blurb verdicts, each read once for the material that earns it.

    The page end asks `blurb_of` for every candidate on every hole of every re-compose: 25,632
    times for one real night, against 72 distinct inputs. The verdict depends only on the item's
    own words (the key above), so one reading per key is the same answer. The object is created
    by the caller that owns the compose and never shared between requests.
    """

    min_chars: int
    """The threshold the compose that owns this cache stated; `more_pool` refuses another."""
    verdicts: dict[bytes, str] = field(default_factory=dict)
    #: The material's own digest, read once per item: a real ask is 25,632 for one night and
    #: hashing every paragraph on each would spend more than the verdict costs. The entry holds
    #: the item itself, so its `id` cannot be reused while the digest is here to answer with.
    digests: dict[int, tuple[object, bytes]] = field(default_factory=dict)

    def of(self, item: object) -> str:
        """The item's blurb, or the empty string when its own words do not state one."""
        token = id(item)
        seen = self.digests.get(token)
        if seen is None or seen[0] is not item:
            seen = (item, _blurb_key(item, self.min_chars))
            self.digests[token] = seen
        key = seen[1]
        found = self.verdicts.get(key)
        if found is None:
            found = blurb_of(item, self.min_chars)
            self.verdicts[key] = found
        return found


def desk_offer_ids(desks: Sequence[DeskPlan], story: str) -> set[str]:
    """Only the article's own desk may offer a story to its page."""
    return next((set(desk.item_ids) for desk in desks if story in desk.item_ids), set())


def more_pool(
    plan: EditorialPlan,
    printed: frozenset[str] | set[str],
    limit: int,
    facts: Mapping[str, object] | None = None,
    *,
    min_blurb_chars: int = 0,
    kinship: frozenset[str] | set[str] = frozenset(),
    words: MoreWords | None = None,
    eligible_ids: set[str] | None = None,
) -> list[str]:
    """The stories a band may spotlight: More's pool, in the editor's own rank (D172).

    The caller can restrict offers to the reading story's own desk. `plan.order` is the editor's
    rank: every item the paper placed,
    feature or row. A story prints once: anything already printed (a read, a row, a brief, an
    earlier band) is out. Kinship to the read's topic breaks a NEAR tie — a related story may pass
    one a single rank above it, never a rank gap.

    The eligibility gate and a cached verdict must read one threshold: a cache made for another
    is refused, never read under this call's number.
    """
    from .more_entries import unprinted_pool

    ranked: list[tuple[int, int, str]] = []
    for rank, item_id in enumerate(unprinted_pool(plan)):
        if item_id in printed or (eligible_ids is not None and item_id not in eligible_ids):
            continue
        if facts is not None and item_id in facts and min_blurb_chars:
            if words is None:
                earned = blurb_of(facts[item_id], min_blurb_chars)
            else:
                if words.min_chars != min_blurb_chars:
                    raise ValueError(
                        "the blurb cache answers a different threshold: "
                        f"made for {words.min_chars} characters, asked for {min_blurb_chars}"
                    )
                earned = words.of(facts[item_id])
            if not earned:
                continue
        near = 1 if item_id in kinship else 0
        ranked.append((rank - near, rank, item_id))
    ranked.sort()
    return [item_id for _, _, item_id in ranked[:limit]]


def fill_last_page(
    paper: PagePlan,
    plan: EditorialPlan,
    style: Style,
    facts: Mapping[str, object],
    cuts: Mapping[str, object],
    *,
    type_scale: object = None,
    words: MoreWords | None = None,
) -> PagePlan:
    """A read's last page: its furniture, then the offers in the owner's order (D221).

    1. **Balance** the read's last spread (whole items move back, no word lost); 2. close it
    (the end mark is already on the last line, then the coda); 3. the **article's own picture**
    when the page still keeps too much air; 4. the **'From More' band** within the edition's
    ration and the family's needs; 5. **designed air**, stated as the choice it is. Every
    offer or refusal leaves a `page_end.*` reason naming the fact that decided it.
    """
    shape = style.pages.shape(plan.inputs.preset.time)
    if not page_end_marks(paper):
        return paper
    frame = next(one for one in style.frames if one.frame_id == paper.frame_id)
    foot = frame.height_px - frame.margin_bottom_px
    width = frame.width_px - frame.margin_left_px - frame.margin_right_px
    # 1. The penultimate page gives back what the last page needs: both end near one depth.
    paper, balance_reasons = balance_last_spread(paper, frame, shape)
    printed = set(paper.printed_bodies)
    drawn = {
        primitive.src
        for page in paper.pages
        for primitive in page.primitives
        if primitive.type == "picture" and primitive.src
    }
    # 2-3. The furniture and the own offer: every read that closed on its mark gets its coda
    #      line, then its own picture when the page still keeps more than the floor's air.
    holes: dict[int, dict[str, object]] = {}
    reasons: list[Reason] = [*balance_reasons]
    for page in paper.pages:
        story = next(
            (
                primitive.item_id
                for primitive in page.primitives
                if primitive.end_mark is not None and primitive.item_id
            ),
            None,
        )
        if story is None or story not in printed:
            continue
        top = max(
            (
                primitive.y_px + primitive.h_px
                for primitive in page.primitives
                if primitive.item_id == story
                and (primitive.group_id or "").startswith(("body:", "tail", "pull:"))
            ),
            default=frame.margin_top_px,
        )
        # The coda closes the story's LAST line, in that line's own column: a two-column
        # page's other column may print lower, and a coda under the lowest ink there would
        # hang under the wrong column, away from the mark it follows.
        ended = next(
            (
                primitive
                for primitive in page.primitives
                if primitive.end_mark is not None and primitive.item_id == story
            ),
            None,
        )
        coda = (
            []
            if any(
                (primitive.group_id or "") == "tail" and primitive.item_id == story
                for primitive in page.primitives
            )
            else _coda_parts(
                style,
                paper.printed_bodies[story],
                (ended.x_px if ended is not None else frame.margin_left_px),
                (ended.y_px + ended.h_px if ended is not None else top) + 10,
                (ended.w_px if ended is not None else width),
            )
        )
        content_top = max([top, *(part.y_px + part.h_px for part in coda)])
        air = (foot - content_top) / max(1, foot)
        own: list[Primitive] = []
        if not page.air and air > shape.empty_floor:
            offer = own_picture(
                style,
                cuts,  # type: ignore[arg-type]
                facts,  # type: ignore[arg-type]
                story,
                printed_end=paper.printed_bodies[story].end_block,
                top=content_top + 10,
                width=width,
                used=drawn,
                type_scale=type_scale,  # type: ignore[arg-type]
                min_px=shape.own_picture_min_px,
                max_px=foot - (content_top + 10),
            )
            if offer is not None:
                parts, depth, source = offer
                if content_top + 10 + depth <= foot:
                    own = [
                        part.model_copy(update={"x_px": part.x_px + frame.margin_left_px})
                        for part in parts
                    ]
                    air_after = (foot - (content_top + 10 + depth)) / max(1, foot)
                    reasons.append(own_picture_reason(story, page.n, depth, air, air_after))
                    content_top += 10 + depth
                    drawn.add(source)
        elif not page.air and ended is not None:
            side = side_picture(
                page,
                frame,
                style,
                cuts,  # type: ignore[arg-type]
                facts,  # type: ignore[arg-type]
                story,
                printed_end=paper.printed_bodies[story].end_block,
                end_x=ended.x_px,
                used=drawn,
                type_scale=type_scale,  # type: ignore[arg-type]
                min_px=shape.own_picture_min_px,
                empty_floor=shape.empty_floor,
            )
            if side is not None:
                own, source, reason = side
                drawn.add(source)
                reasons.append(reason)
        holes[page.n] = {
            "story": story,
            "top": content_top,
            "share": max(0, foot - content_top) / max(1, foot),
            "coda": coda,
            "own": own,
        }
    # 4. The ration: every hole that can take a band is measured first, and the offers that
    #    make their page legal are spent before the ones that only shrink a hole; then the
    #    edition cap and the spread gap decide. The largest hole is not automatically first:
    #    a band that cannot fill a page is no better than the page's own air (D221).
    candidates: list[tuple[int, BandChoice, float, list[Reason]]] = []
    used_forms: set[str] = set()
    by_number = {one.n: one for one in paper.pages}

    def band_for(
        number: int, story: str, share: float, top: int, avoid: frozenset[str] | set[str]
    ) -> tuple[BandChoice | None, list[Reason]]:
        """The band this hole's page can take, from the stories no other band has taken."""
        pool = [
            item_id
            for item_id in more_pool(
                plan,
                printed,
                max(shape.band_pool, shape.band_max),
                facts,  # type: ignore[arg-type]
                min_blurb_chars=shape.blurb_min_chars,
                words=words,
                eligible_ids=desk_offer_ids(plan.desks, story) if plan.desks else None,
            )
            if item_id in facts and item_id not in avoid
        ]
        page = by_number[number]
        has_picture = any(
            primitive.type == "picture" and primitive.item_id == story
            for primitive in page.primitives
        )
        return choose_band(
            style,
            shape,
            paper.frame_id,
            cuts,  # type: ignore[arg-type]
            facts,  # type: ignore[arg-type]
            pool,
            story=story,
            page=number,
            page_has_picture=has_picture,
            share=share,
            hole_px=foot - top,
            width=width,
            type_scale=type_scale,  # type: ignore[arg-type]
            used=used_forms,
        )

    for number in sorted(holes, key=lambda one: -float(holes[one]["share"])):  # type: ignore[arg-type]
        if by_number[number].air:
            continue
        story = str(holes[number]["story"])
        share = float(holes[number]["share"])  # type: ignore[arg-type]
        top = int(holes[number]["top"])  # type: ignore[arg-type]
        name = shape.name or shape.default_name
        if shape.band_max <= 0:
            reasons.append(_rationed(story, number, share, shape, "no_family", name))
            continue
        if share < shape.band_min_share:
            reasons.append(_rationed(story, number, share, shape, "hole_too_small", name))
            continue
        if share > shape.band_max_share:
            reasons.append(_rationed(story, number, share, shape, "hole_too_large", name))
            continue
        choice, causes = band_for(number, story, share, top, frozenset())
        if choice is None:
            reasons.extend(causes)
            reasons.append(_rationed(story, number, share, shape, "no_form_fits", name))
            continue
        if choice.anchor == "foot":
            final_air = FOOT_AIR_PX / max(1, foot)
        else:
            final_air = max(0, foot - (top + KICKER_AIR_PX + choice.height_px)) / max(1, foot)
        candidates.append((number, choice, final_air, causes))
    # The offers that make a page legal go first; the rest are spent on the emptiest pages.
    candidates.sort(
        key=lambda one: (
            one[2] > shape.empty_floor,
            one[2] if one[2] <= shape.empty_floor else -one[2],
        )
    )
    ration = shape.band_ration(paper.frame_id, style.frames[0].frame_id)
    chosen: list[int] = []
    choices: dict[int, BandChoice] = {}
    taken: set[str] = set()
    for number, choice, _, causes in candidates:
        story = str(holes[number]["story"])
        share = float(holes[number]["share"])  # type: ignore[arg-type]
        name = shape.name or shape.default_name
        if taken.intersection(choice.stories):
            # **A story prints once.** Two holes were offered the same stories before either
            # band was chosen; the later one chooses again from what the earlier left.
            choice, again = band_for(
                number,
                story,
                share,
                int(holes[number]["top"]),
                taken,  # type: ignore[arg-type]
            )
            causes = [*causes, *again]
            if choice is None:
                reasons.extend(causes)
                reasons.append(_rationed(story, number, share, shape, "stories_taken", name))
                continue
        reasons.extend(causes)
        if len(chosen) >= ration:
            reasons.append(_rationed(story, number, share, shape, "edition_rationed", name))
            continue
        if any(abs(number - other) <= shape.band_spread_gap for other in chosen):
            reasons.append(_rationed(story, number, share, shape, "neighbouring_spread", name))
            continue
        chosen.append(number)
        choices[number] = choice
        reasons.append(form_reason(story, number, share, choice.form, choice.cause, shape))
        taken.update(choice.stories)
        used_forms.add(choice.form)
    # 5-6. The placement and the stated air: coda, own picture, the band anchored where its
    #      form says; a page that keeps more air than the floor states it as its choice.
    pages: list[Page] = []
    for page in paper.pages:
        primitives = list(page.primitives)
        closing = holes.get(page.n)
        if closing is None:
            pages.append(page)
            continue
        top = int(closing["top"])  # type: ignore[arg-type]
        primitives.extend(closing["coda"])  # type: ignore[arg-type]
        primitives.extend(closing["own"])  # type: ignore[arg-type]
        choice = choices.get(page.n)
        if choice is None and not closing["own"]:  # type: ignore[index]
            # No offer took this page: the coda moves into the calm field it leaves, centred,
            # so the air is the page's rest and not a hole the reader cannot name. The field
            # is page-wide, so it may begin below the deepest ink on either column, never
            # below the end mark alone: a mark low in one column with words still printing
            # under it in the other would set the coda through the other's lines (1 Dec a4
            # p5). Where the field cannot fit above the foot, the coda stays under its own
            # mark, in that mark's column, where it cannot cross the other column's ink.
            kept = [one for one in primitives if (one.group_id or "") != "tail"]
            deepest = max(
                (one.y_px + one.h_px for one in kept if one.role not in ("folio", "masthead")),
                default=top,
            )
            field = _calm_field(
                style,
                paper.printed_bodies[str(closing["story"])],
                frame,
                deepest,
                foot,
            )
            if field and max(part.y_px + part.h_px for part in field) <= foot:
                primitives = [*kept, *field]
        if choice is not None:
            parts = [
                part.model_copy(
                    update={
                        "x_px": part.x_px + frame.margin_left_px,
                        "y_px": part.y_px + top + KICKER_AIR_PX,
                    }
                )
                for part in choice.parts
            ]
            anchor = choice.anchor
            if anchor == "foot":
                bottom = max(part.y_px + part.h_px for part in parts)
                slide = max(0, (foot - FOOT_AIR_PX) - bottom)
                parts = [part.model_copy(update={"y_px": part.y_px + slide}) for part in parts]
            primitives.extend(parts)
        deepest = max(
            (one.y_px + one.h_px for one in primitives if one.role not in ("folio", "masthead")),
            default=frame.margin_top_px,
        )
        slack = max(0, foot - deepest)
        fit = [
            move.model_copy(update={"params": {**move.params, "slack_px": slack}})
            if move.code == "fit.leave_slack_at_foot"
            else move
            for move in page.fit
        ]
        pages.append(
            page.model_copy(update={"primitives": primitives, "slack_px": slack, "fit": fit})
        )
        air = (foot - deepest) / max(1, foot)
        if air > shape.empty_floor:
            reasons.append(designed_air(str(closing["story"]), page.n, air))
    order = [
        PrimitiveRef(page_n=page.n, index=index)
        for page in pages
        for index in range(len(page.primitives))
    ]
    filled = paper.model_copy(update={"pages": pages, "reading_order": order})
    return filled.model_copy(update={"findings": [*filled.findings, *reasons]})


def _coda_parts(style: Style, body: object, x_px: int, y_px: int, width: int) -> list[Primitive]:
    """The read's one coda line, under the mark, in the paper's own tail voice (D170).

    A page form that already printed the tail (a mixed piece, a lead) keeps it: this draws the
    line only where the pour left it out, so one read never states its close twice.
    """
    from .printed_body import label as cut_label

    printed_number = getattr(body, "printed_number", None)
    total_number = getattr(body, "total_number", None)
    if printed_number is None or total_number is None:
        return []
    keyed = cut_label(style, "labels.body_cut.tail", printed_number, total_number)
    if not keyed.text:
        return []
    type_row = style.types["meta"]
    line = TextLine(text=keyed.text, width_px=min(width, max(40, len(keyed.text) * 7)))
    return [
        Primitive(
            type="text",
            role="credit",
            x_px=x_px,
            y_px=y_px,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=style.fonts[type_row.cut].metrics_id,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[line],
            item_id=getattr(body, "item_id", None),
            group_id="tail",
            tone="ink",
            numbers=list(keyed.numbers),
        )
    ]


def _calm_field(
    style: Style, body: object, frame: object, top_px: int, foot: int
) -> list[Primitive]:
    """The end mark and coda set in a stated calm field: a book's last page, centred optically.

    A page that keeps more air than the floor is not left as a silent hole: its coda moves into
    the field at the optical centre (a little above the middle), under a short centred rule, so
    the white reads as the page's rest and not as a page that failed to fill (owner, D221/D224).
    """
    from .printed_body import label as cut_label

    printed_number = getattr(body, "printed_number", None)
    total_number = getattr(body, "total_number", None)
    if printed_number is None or total_number is None:
        return []
    keyed = cut_label(style, "labels.body_cut.tail", printed_number, total_number)
    if not keyed.text:
        return []
    type_row = style.types["meta"]
    width = max(40, len(keyed.text) * 7)
    field = max(0, foot - top_px)
    mid = top_px + int(field * 0.42)
    centre = int(getattr(frame, "width_px", 0) // 2)
    cut = style.fonts[type_row.cut].metrics_id
    return [
        Primitive(
            type="rule",
            role="rule",
            tone="soft",
            x_px=centre - 60,
            y_px=mid,
            w_px=120,
            h_px=1,
            cut=cut,
            size_px=1,
            line_px=1,
        ),
        Primitive(
            type="text",
            role="credit",
            x_px=centre - width // 2,
            y_px=mid + 16,
            w_px=width,
            h_px=int(type_row.size_px) + 4,
            cut=cut,
            size_px=type_row.size_px,
            line_px=int(type_row.size_px) + 4,
            lines=[TextLine(text=keyed.text, width_px=width)],
            item_id=getattr(body, "item_id", None),
            group_id="tail",
            tone="ink",
            numbers=list(keyed.numbers),
        ),
    ]


def _rationed(story: str, page: int, share: float, shape: object, reason: str, name: str) -> Reason:
    """Why one band did not print: the fact that refused it, never prose (owner, D183)."""
    return Reason(
        kind="editor",
        code="page_end.band_rationed",
        params={
            "item": story,
            "page": page,
            "hole_share": round(share, 3),
            "shape": name,
            "cause": reason,
            "band_min_share": getattr(shape, "band_min_share", 0),
            "band_max_share": getattr(shape, "band_max_share", 0),
            "band_max_per_edition": getattr(shape, "band_max_per_edition", 0),
        },
    )


def page_end_marks(paper: PagePlan) -> list[tuple[int, str]]:
    """The reads that closed on their mark, with the page each closed on."""
    found: list[tuple[int, str]] = []
    for page in paper.pages:
        for primitive in page.primitives:
            if primitive.end_mark is not None and primitive.item_id:
                found.append((page.n, primitive.item_id))
    return found
