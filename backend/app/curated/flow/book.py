"""The book: an editorial plan composed into one page plan, cover to end panel.

`flow.js`'s `layout()` is the reference here: the cover and contents lead with their page
numbers, every section is poured, and the end panel closes on the last page's spare room
(§7.6). The scale search of §7.5 step 3 is not ported yet: `scale_step` is 0.

The furniture (`furniture/`) decides what prints; this module decides where it stands.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence

from app.curated.contracts.common import FitCode, Reason
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.page_plan import Page, PagePlan, Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import GLYPH_MISSING, Cut, load_cut

from .desks import desk_page, has_still
from .errors import FlowError
from .furniture import contents_pages, cover_holds_pairing, cover_page, end_panel
from .furniture.contents import contents_page_count
from .furniture.covers import choose_cover, cover_shape, family_reason, is_quiet_day, lead_family
from .furniture.end import END_FOOT_AIR_PX, Panel
from .furniture.head import folio, head, inset
from .pieces import length_label, pictures_of, src_key
from .plan import Edition, page_plan
from .pour import pour
from .sections import build, lead_on_cover
from .settlement import settled_plan
from .versions import require_current_inputs


def cuts_for(style: Style) -> dict[str, Cut]:
    """Every cut the style draws, loaded from its committed table (§2.6)."""
    return {font.metrics_id: load_cut(font.metrics_id) for font in style.fonts.values()}


def compose(
    *,
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut] | None = None,
    frame_id: str = "a4",
    judge: Callable[[PagePlan, Frame], float | tuple[float, ...]] | None = None,
    goodbye: str = "",
) -> PagePlan:
    """Compose an edition's page plan in `frame_id`'s frame, at the scale it fills best.

    `judge` scores a desk paper's candidate arrangements (the caller passes
    `critic.rhythm.score`, which states the pass share, the entry share, then the clarity
    share); without one, the cheapest arrangement wins.

    `flow.js`'s `layout()`: every setting of `style.fit.scale_steps` is composed, the one with
    the least empty space is kept, and the plan says which it was (§7.5 step 3). "Least empty
    space" is the edition's own change, its pages, the room it leaves and the room the end
    panel needs, weighted by the style (`_cost`). The smallest change wins a tie, because the
    style lists 0 first and a strictly cheaper edition has to beat it. `badness` is the
    critic's.
    """
    require_current_inputs(style, plan, facts)
    frame = next((f for f in style.frames if f.frame_id == frame_id), None)
    if frame is None:
        raise FlowError(f"the style has no frame `{frame_id}`")
    tables = dict(cuts) if cuts is not None else cuts_for(style)
    steps = list(style.fit.scale_steps) or [0.0]
    if plan.desks:
        from . import arrange

        def composed_at(
            style: Style,
            plan: EditorialPlan,
            facts: Mapping[str, ItemFacts],
            cuts: Mapping[str, Cut],
            frame: Frame,
            step: float,
            arrangements: Mapping[str, str],
            templates: Mapping[str, str],
            crowns: Mapping[int, str] | None = None,
        ) -> PagePlan:
            return _compose_at(
                style,
                plan,
                facts,
                cuts,
                frame,
                step,
                arrangements,
                templates,
                crowns,
                goodbye=goodbye,
            )

        return arrange.choose(
            style=style,
            plan=plan,
            facts=facts,
            cuts=tables,
            frame=frame,
            steps=steps,
            compose_at=composed_at,
            cost=_cost,
            judge=judge,
        )
    best: tuple[float, float, PagePlan] | None = None
    for step in steps:
        composed = _compose_at(style, plan, facts, tables, frame, step, goodbye=goodbye)
        cost = _cost(composed, step, style, frame)
        if best is None or cost < best[0]:
            best = (cost, step, composed)
    if best is None:  # pragma: no cover - `steps` is never empty
        raise FlowError("the style names no scale to compose the edition at")
    return best[2]


def _compose_at(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    tables: Mapping[str, Cut],
    frame: Frame,
    step: float,
    arrangements: Mapping[str, str] | None = None,
    templates: Mapping[str, str] | None = None,
    crowns: Mapping[int, str] | None = None,
    goodbye: str = "",
) -> PagePlan:
    """One edition at one scale: every section poured, the front matter, the end panel.

    The contents may need more than one page (a day with fourteen features), and every page
    number depends on how many pages stand in front of the first body page: the count comes
    first, from a form that needs no page numbers, and sets the offset the pour starts at.
    """
    plan = settled_plan(style, plan, facts, step)
    # A quiet day folds its front matter into the cover: no contents page, either frame
    # (owner, capture 3057aeec), so the body begins on page 2.
    has_contents = not is_quiet_day(plan) and (
        bool(plan.desks) or len(plan.features) > style.pages.contents.min_features
    )
    offset = 1 + (contents_page_count(style, plan, facts, tables, frame) if has_contents else 0)
    opener, stated = _opener_picture(plan, facts)
    # The cover holds a video lead's pairing or hands its items to the rundown; the pour needs
    # the answer first, because a paired item leaves the rundown (§8.0, 16 November).
    on_cover = lead_on_cover(style, plan, facts) and cover_holds_pairing(
        style, plan, facts, tables, frame
    )
    # The cover is page one, and it is composed last (it needs every page number). Its still is
    # therefore reserved here, before the body is built: the registry the builder shares with
    # the compositor and the notices starts with it, so no page after the cover prints that
    # file again and the cover does not have to give up its own picture (§15 rule 8).
    claimed = _cover_claim(style, plan, facts)
    built = build(
        style,
        plan,
        facts,
        tables,
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
        scale=step,
        lead_picture=opener,
        lead_picture_stated=stated,
        type_scale=frame.type_scale,
        pairing_on_cover=on_cover,
        arrangements=arrangements,
        templates=templates,
        crowns=crowns,
        drawn=claimed,
    )
    poured = pour(
        built,
        style=style,
        frame=frame,
        cuts=tables,
        edition=_edition(plan, style),
        offset=offset,
        reserve_px=_panel_reserve(style, plan, facts, tables, frame),
    )
    body = list(poured.pages)
    pages = _page_of(body)
    # A video lead's page is the cover (§8.0, the owner's decision of 16 November): the build
    # prints no watch page for it in the body, so the cover states the lead as the feature it
    # prints and the page number the contents prints for it is the cover's own.
    on_the_cover = plan.lead is not None and plan.lead not in pages
    if on_the_cover:
        pages[str(plan.lead)] = 1
    cover = cover_page(
        style,
        plan,
        facts,
        tables,
        frame,
        n=1,
        refs=pages,
        pairing_on_cover=on_cover,
        drawn=claimed,
    )
    front = [cover.model_copy(update={"feats": [str(plan.lead)]}) if on_the_cover else cover]
    if has_contents:
        front.extend(
            contents_pages(
                style,
                plan,
                facts,
                tables,
                frame,
                n=2,
                refs=pages,
                rundown_page=pages.get(RUNDOWN, 0),
                desk_pages=desk_pages(plan, pages),
            )
        )
    body = _close(style, plan, facts, tables, frame, body, goodbye=goodbye)
    body = [_furnished(style, plan, facts, tables, frame, page) for page in body]
    front = [_furnished(style, plan, facts, tables, frame, page) for page in front]
    edition = _edition(plan, style)
    composed = page_plan(style, frame, [*front, *body], edition, plan.ledger)
    findings = [
        *_glyph_findings(built),
        *_layout_findings(built),
        *poured.crowns,
    ]
    # The Look's lead family shapes the cover chooser; when it did, the plan says so
    # (`cover.family` or `cover.family_fallback`), never in prose (§2.10).
    family = family_reason(style, plan, facts)
    if family is not None:
        findings.append(family)
    return composed.model_copy(update={"scale_step": step, "findings": findings})


def _layout_findings(sections: Sequence[object]) -> list[Reason]:
    """Every layout choice a section states, as reasons: the template a department printed in.

    A composed department picks its page template from the ones its material can open on
    (`deskflow.TEMPLATE_ORDER`), and the choice is a decision a reader may want to see: the
    reason names the template and the share of the body box its opening band filled. It rides
    the section, so the edition states it beside its glyph, cover and arrangement reasons.
    """
    return [
        reason for section in sections if (reason := getattr(section, "finding", None)) is not None
    ]


def _cover_claim(style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts]) -> set[str]:
    """The still the cover will print, reserved before the body is built.

    A cover that prints no picture (a "type only" layout, a lead with no file, a missing file)
    claims nothing. Otherwise it claims the lead's still, which is what `cover_page` draws: the
    body is built against this set, so the one file appears once and it appears on page one.
    """
    if plan.lead is None:
        return set()
    layout = choose_cover(plan, facts, lead_family(style))
    item = facts.get(plan.lead)
    picture = item.picture if item is not None else None
    if not layout.picture or picture is None:
        return set()
    if picture.missing or not (picture.url or "").strip():
        return set()
    return {src_key(picture.url)}


def _glyph_findings(sections: Sequence[object]) -> list[Reason]:
    """One reason for every character the edition had to substitute, merged from its parts.

    A text hands up one reason per text (a block, a row); the edition states one for the whole
    paper, with every codepoint and how often it appeared — `typeset.glyph_missing`. A paper
    may never refuse over a glyph its typeface lacks (the owner's rule, 16 November), so the
    edition says which characters it could not draw instead.
    """
    counts: Counter[str] = Counter()
    for section in sections:
        items = list(getattr(section, "items", ()))
        parts = [
            *getattr(section, "head", ()),
            *(part for item in items for part in getattr(item, "parts", ())),
        ]
        reasons = [
            *(reason for part in parts for reason in getattr(part, "glyphs", ())),
            *(reason for item in items for reason in getattr(item, "glyphs", ())),
        ]
        for reason in reasons:
            for code, count in reason.params.items():
                counts[code] += int(count)
    if not counts:
        return []
    return [
        Reason(kind="limit", code=GLYPH_MISSING, params=dict(sorted(counts.items()))),
    ]


#: The weights of the edition's cost, until the style states them (§7.5 step 3, flow.js's own).
SCALE_WEIGHT_PX = 1500.0
PAGE_WEIGHT_PX = 200.0
SLACK_DIVISOR = 10.0
PANEL_FREE_PX = 560.0
PANEL_DIVISOR = 10.0


def _cost(plan: PagePlan, step: float, style: Style, frame: Frame) -> float:
    """How much empty space an edition at one scale leaves, in `flow.js`'s own money.

    A step of the scale costs, each page costs, every page that falls more than a line short
    costs the square of its slack, and an end panel that needs more than a screenful costs the
    square of its excess. The weights are the style's where it states them.
    """
    weights = _weights(style)
    body = [page for page in plan.pages if page.role == "body"]
    cost = abs(step) * weights["scale"] + len(body) * weights["page"]
    for page in body:
        if page.slack_px > frame.line_px:
            cost += page.slack_px**2 / weights["slack"]
    room = _panel_room(plan)
    if room > weights["panel_free"]:
        cost += (room - weights["panel_free"]) ** 2 / weights["panel"]
    return cost


def _weights(style: Style) -> dict[str, float]:
    """The cost's weights: the step-3 move's parameters where the style states them."""
    params: Mapping[str, object] = {}
    for move in style.fit.moves:
        if move.step == 3:
            params = move.params
            break
    return {
        "scale": float(params.get("scale_cost_px", SCALE_WEIGHT_PX)),  # type: ignore[arg-type]
        "page": float(params.get("page_cost_px", PAGE_WEIGHT_PX)),  # type: ignore[arg-type]
        "slack": float(params.get("slack_cost_div", SLACK_DIVISOR)),  # type: ignore[arg-type]
        "panel_free": float(params.get("panel_free_px", PANEL_FREE_PX)),  # type: ignore[arg-type]
        "panel": float(params.get("panel_cost_div", PANEL_DIVISOR)),  # type: ignore[arg-type]
    }


def _panel_room(plan: PagePlan) -> int:
    """The room the end panel took, off the page's fit record (0 when it took none)."""
    for page in reversed(plan.pages):
        for record in page.fit:
            if record.code.startswith("fit.end_panel"):
                return int(record.params["room_px"])
    return 0


#: The key the page map gives the rundown, which the contents names but no item owns.
RUNDOWN = "_rundown"

#: The section a page of the rundown reports, which is how the contents finds it.
RUNDOWN_SECTION = "rundown"

#: The role the back cover's content box is named by (page kit §7.7).
BACK_COVER = "back-cover"


def _opener_picture(
    plan: EditorialPlan, facts: Mapping[str, ItemFacts]
) -> tuple[Picture | None, bool]:
    """The picture the lead's opener prints, and whether that answer is the whole truth.

    The owner's decision of 16 November (plan §8.0): the lead's picture appears once on a
    spread. The cover shows it, so the opener takes the item's *second* picture - a body image -
    and a lead with one picture prints its opener without art rather than the same file twice.
    A lead with no picture states nothing, and the opener is what it always was.
    """
    if plan.lead is None:
        return None, False
    item = facts.get(plan.lead)
    if item is None:
        return None, False
    pictures = pictures_of(item)
    if not pictures:
        return None, False
    # The second picture is asked whether it paints before it is drawn: the picture desk's rule
    # (`desks.has_still`) reads only the item's own still, so the body image is asked as a
    # one-picture view of the item. A body image that is a beacon or one flat tone draws no art
    # and the opener states that plainly (§15 rule 8, DK0402's refusal).
    body = [one for one in pictures[1:] if _paints(item, one)]
    return (body[0] if body else None), True


def _paints(item: ItemFacts, picture: Picture) -> bool:
    """Whether one of the item's pictures is a still a page may draw (`desks.has_still`)."""
    return has_still(item.model_copy(update={"picture": picture}))


def _edition(plan: EditorialPlan, style: Style) -> Edition:
    """What the plan needs to name itself: the edition, its section and its item.

    A rundown edition names no lead (§8.0), so it names its first row instead: the plan's
    `Edition` carries one item id, and every page's block group reads it.
    """
    if plan.lead is not None:
        return Edition(edition_id=plan.edition_id, section="lead", item_id=plan.lead)
    rows = [item_id for group in plan.rundown for item_id in group.item_ids]
    return Edition(edition_id=plan.edition_id, section="rundown", item_id=rows[0] if rows else "")


def desk_pages(plan: EditorialPlan, pages: Mapping[str, int]) -> dict[str, int] | None:
    """The page each desk starts on: the first page any of its items prints on, or none.

    A desk whose items print nowhere has no page, and the contents gives it its one line
    instead (DK0382's brief). Both this page and the cover's desk digest read
    `desks.desk_page`, so the two cannot disagree.
    """
    if not plan.desks:
        return None
    out: dict[str, int] = {}
    for desk in plan.desks:
        page = desk_page(desk, pages)
        if page is not None:
            out[desk.desk_id] = page
    return out


def _page_of(body: Sequence[Page]) -> dict[str, int]:
    """The page each item first prints on, which is the number the cover and contents print."""
    pages: dict[str, int] = {}
    for page in body:
        for item_id in (*page.feats, *page.rids):
            pages.setdefault(item_id, page.n)
        if page.section == RUNDOWN_SECTION:
            pages.setdefault(RUNDOWN, page.n)
    return pages


def _close(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    body: list[Page],
    *,
    goodbye: str = "",
) -> list[Page]:
    """The end panel: on the room the last page leaves, or on a stock page of its own (§7.6).

    The pour kept the band's room back on the pages it filled, so a page can only fall short
    of the panel when the last section ends in it. When even the band does not fit there, the
    panel takes the back cover, as `flow.js` does.
    """
    if not body:
        return body
    last = body[-1]
    space = style.tokens.spacing_px[2]
    room = max(bottom(frame) - _deepest(last) - space, 0)
    panel = _panel_that_fits(style, plan, facts, cuts, frame, room, goodbye=goodbye)
    if panel is None:
        return _back_cover(style, plan, facts, cuts, frame, body, goodbye=goodbye)
    # The panel is written from the frame's top edge, so move it to where it stands.
    top = _deepest(last) + space - _top(frame)
    body[-1] = last.model_copy(
        update={
            "primitives": [*last.primitives, *_shift(panel.primitives, top)],
            "slack_px": 0,
            "fit": [
                *last.fit,
                FitCode(
                    step=5,
                    code="fit.end_panel_closes_the_page",
                    params={"room_px": room, "form": panel.form, "panel_px": panel.height_px},
                ),
                *(
                    [
                        FitCode(
                            step=5,
                            code="fit.end_field",
                            params={"field_px": panel.field_px},
                        )
                    ]
                    if panel.field_px
                    else []
                ),
            ],
        }
    )
    return body


def _panel_that_fits(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    room: int,
    *,
    goodbye: str = "",
) -> Panel | None:
    """The panel that stands in the room the last page leaves, or None for the back cover.

    `flow.js` measures the panel and compares it with the room; a style states the room each
    form needs, so the smallest form is tried when the allowed one is taller (a panel 200 px
    over the foot is not something a reader should ever see).
    """
    for ask in (room, _least_room(style)):
        panel = end_panel(style, plan, facts, cuts, frame, room_px=ask, goodbye=goodbye)
        # The mark stands at the panel's foot: a panel that fills the room leaves only a few
        # pixels of air (7 px on Fair's a4 live day), so a taller one takes the back cover.
        if panel.height_px <= room - END_FOOT_AIR_PX:
            return panel
    return None


def _back_cover(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    body: list[Page],
    *,
    goodbye: str = "",
) -> list[Page]:
    """The panel on a page of its own, in the box a page with no running head may use.

    It prints on the stock colour, starts where the cover starts and runs to the cover's foot:
    a back cover is the cover's twin (page kit §7.6, §7.7).
    """
    box = inset(style, frame, BACK_COVER)
    panel = end_panel(style, plan, facts, cuts, frame, room_px=box.height_px, goodbye=goodbye)
    return [
        *body,
        Page(
            n=body[-1].n + 1,
            role="back-cover",
            section="end",
            stock=True,
            air=True,
            slack_px=0,
            fit=[
                FitCode(
                    step=5,
                    code="fit.end_panel_takes_its_own_page",
                    params={
                        "room_px": box.height_px,
                        "form": panel.form,
                        "panel_px": panel.height_px,
                    },
                ),
                *(
                    [
                        FitCode(
                            step=5,
                            code="fit.end_field",
                            params={"field_px": panel.field_px},
                        )
                    ]
                    if panel.field_px
                    else []
                ),
            ],
            primitives=_shift(panel.primitives, box.top_px - _top(frame)),
        ),
    ]


#: The group the running head prints under. A page's head is furniture of the page, not the
#: head of the first piece that stands under it: named, so the judge reads it as its own small
#: piece instead of widening the first cell of the page to the whole measure (that widening
#: flattened every spread's dominance: 646 x 323 px against 646 x 303 px, wanted 1.8x).
RUNNING_HEAD_GROUP = "head:page"


def _furnished(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
    page: Page,
) -> Page:
    """The running head and the folio a page prints about itself (page kit §2).

    They stand in the frame's margins - the head in the 51 px band above the flow, the folio
    34 px above the foot - so they name no item and move no page's flow. A body page's head
    names the reading section of the first thing it prints and that feature's length; the
    cover prints the folio alone, because the masthead is its head.
    """
    above: list[Primitive] = []
    if page.role == "body":
        above = [
            one.model_copy(update={"group_id": RUNNING_HEAD_GROUP})
            for one in head(
                style,
                plan,
                frame,
                section=_section_name(style, plan, page),
                label=_section_label(style, plan, facts, page),
                cuts=cuts,
            )
        ]
    # The cover is the only page that knows which shape it drew, so it is the only page whose
    # folio names it (`Cover · picture lead`). A body page passes nothing (DK0397's folio).
    shape = cover_shape(plan, facts, lead_family(style)) if page.role == "cover" else ""
    below = folio(style, plan, frame, page.n, cuts=cuts, shape=shape)
    return page.model_copy(update={"primitives": [*above, *page.primitives, *below]})


def _section_name(style: Style, plan: EditorialPlan, page: Page) -> str:
    """The reading section a page's first feature belongs to, or `The rundown` for its rows.

    `flow.js` takes the section from the first item the page prints: a feature's section is
    the rundown group that names it (`sectionOf`), and every rundown row is tagged
    `The rundown`. A page whose first content is a row therefore names the rundown.

    A paper that prints desks names the desk instead (plan §8.0): a page prints rows of the
    desk it belongs to, and its running head says the section's own name, never "The rundown".
    """
    desk = _desk_of(plan, page)
    if desk is not None:
        return desk
    if not page.feats:
        return style.labels.get("rundown.title", "The rundown") if page.rids else ""
    feature = page.feats[0]
    for group in plan.rundown:
        if feature in group.features or feature in group.item_ids:
            return style.labels.get(f"sections.{group.group_id}", group.group_id)
    return ""


def _desk_of(plan: EditorialPlan, page: Page) -> str | None:
    """The name of the desk a page prints for, or None on the legacy path (plan §8.0).

    A desk's rows carry the desk's id in their group (`rundown:desk:<id>:<item>`) and its
    front carries it in its own (`desk:<id>`), so the running head reads the page and names
    the section a reader is in.
    """
    for primitive in page.primitives:
        group = primitive.group_id or ""
        desk_id = ""
        if group.startswith("rundown:desk:"):
            desk_id = group.split(":", 3)[2]
        elif group.startswith("desk:"):
            desk_id = group.split(":", 1)[1]
        if desk_id:
            for desk in plan.desks:
                if desk.desk_id == desk_id:
                    return desk.name
    return None


def _section_label(
    style: Style, plan: EditorialPlan, facts: Mapping[str, ItemFacts], page: Page
) -> str:
    """The length of the feature the page's head names, in the paper's words (§5)."""
    if not page.feats:
        return ""
    item = facts.get(page.feats[0])
    return str(length_label(style, item, plan.ledger)) if item is not None else ""


def _panel_reserve(
    style: Style,
    plan: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    cuts: Mapping[str, Cut],
    frame: Frame,
) -> int:
    """The room the last section's pages hold back for the end panel (§7.6).

    `flow.js` measures the panel in its two page-closing forms and keeps the room of the
    smaller, plus the 24 px the panel stands under: `reserve = endH + 24`. A style that
    states the band's least room but no forms' heights still gets that room held back, so a
    book written before the panel had forms composes.
    """
    end = style.pages.end
    heights = [
        end_panel(style, plan, facts, cuts, frame, room_px=room).height_px
        for form, room in (("band", end.min_band_px), ("stack", end.min_stack_px))
        if form in end.forms and room is not None
    ]
    least = min(heights) if heights else _least_room(style)
    return least + style.tokens.spacing_px[2]


def _least_room(style: Style) -> int:
    """The least room the end panel needs: the band's own minimum, or none at all (§7.6)."""
    return style.pages.end.min_band_px or 0


def _shift(primitives: Sequence[Primitive], dy: int) -> list[Primitive]:
    """The same primitives, moved down the page."""
    return [primitive.model_copy(update={"y_px": primitive.y_px + dy}) for primitive in primitives]


def _deepest(page: Page) -> int:
    return max((primitive.y_px + primitive.h_px for primitive in page.primitives), default=0)


def _top(frame: Frame) -> int:
    return frame.margin_top_px


def bottom(frame: Frame) -> int:
    """The foot of the flow, where a page's content may end."""
    return frame.height_px - frame.margin_bottom_px
