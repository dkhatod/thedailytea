"""A desk's chosen page compositions take the pages its budget allows (D154, ADR-0121).

A desk row states **candidate page compositions** (`contracts/desk_records.py::DeskComposition`),
and each states the pages it needs (`pages`, default 1). `flow/desk_compositions.py` chooses which
one prints, and states why. The desk's `page_cap` is the budget every one of those pages is
counted against: the same count `flow/reading_front.py` and `flow/compose_settle.py` read, so the
paper's page count follows one data row. Nothing here names a desk, a section, a source or a
composition.

The procedure, once for every desk:

1. **Ask the book** which compositions this desk's pages print, from the night's own offers.
2. **Count the pages** they ask for against the budget: a composition gets whole pages, and one
the budget cannot reach is not placed — it states itself (`desk.form_unplaced`) and no page is
   drawn over or invented above the cap.
3. **Give every page to a composition.** The desk's own pages come first; one that needs a page
   more takes the page after the desk's last, and every page after it is renumbered, so
   `PagePlan`'s one rule (numbers run 1..N) holds on the paper the reader draws.
4. **Draw the composition** into its page, over the desk's own furniture (its folio, its running
   head), on the desk's Look: the page states its ground, its desk and its section, because the
   reader paints a stock page from the page's own palette. The page then carries its desk's own
   form marks, so a composition page is a department's letterhead and not an orphan.

A composition draws in **page space** (see `flow/pages/part_adapter.py`): primitives it returns are
the ones the reader draws, already inside the frame's margins.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import (
    DeskComposition,
    DeskRecord,
    FeatureSpec,
    PlateSpec,
    RoomSpec,
)
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Page, Palette, Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.wall_spec import WallSpec

from .column_items import src_key
from .compile_form_marks import compile_form_marks
from .desk_compositions import CHOSEN, candidates, chosen_compositions, page_budget
from .desk_direction import direction_of as _direction_of
from .desk_offers import offers_of
from .form_material import house_night
from .furniture.head import folio
from .plan_assemble import palette_for_look

#: The furniture a page keeps when a form draws over it: its folio and its credit line.
FURNITURE = frozenset({"credit", "folio"})


@dataclass(frozen=True)
class _PlateAsk:
    """What a procedure needs beyond its slot: its page's share, the frame's pick, direction."""

    offset: int = 0
    taken: str = ""
    direction: FormDirection | None = None
    #: The stories the desk's earlier pages seated: a ledger takes what is left.
    seated: tuple[str, ...] = ()
    ledger_total: int | None = None
    tape: bool = True
    drawn_keys: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Drawn:
    """What one composition procedure measured and drew: its page, its reasons, its pick."""

    primitives: list[Primitive]
    reasons: list[Reason]
    chosen: str = ""
    #: The stories the page seated, for a form that prints more than one: the desk prints the
    #: rest as its own rows, so nothing it claims is dropped.
    placed: tuple[str, ...] = ()


@dataclass(frozen=True)
class Slot:
    """One placed composition: the page it starts at, how many pages, its row and its spec."""

    first: int
    count: int
    name: str
    form: str
    spec: FeatureSpec | WallSpec | PlateSpec | RoomSpec
    finding: Reason | None = None


def stated_forms(
    record: DeskRecord,
) -> list[tuple[str, FeatureSpec | WallSpec | PlateSpec | RoomSpec]]:
    """The drawing rows a desk states, in the row's own order: one per candidate composition.

    A style written before `compositions` existed states `feature` / `wall`, and
    `flow/desk_compositions.candidates` reads those two as its one-candidate case. This is the
    one place a caller asks "does this desk state a page of its own", so a new procedure joins
    `PROCEDURES` and nothing else changes.
    """
    out: list[tuple[str, FeatureSpec | WallSpec | PlateSpec | RoomSpec]] = []
    for one in candidates(record):
        spec = one.spec()
        if spec is not None:
            out.append((one.name, spec))
    return out


def desk_forms(
    pages: Sequence[Page],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
) -> tuple[list[Page], list[Reason]]:
    """Give every desk its chosen page compositions the pages its budget pays for, and draw.

    The chooser runs FIRST, on the material the night holds, so a composition no need earns is
    never drawn: equality is a claim, not a fallback. A desk whose every candidate is refused
    keeps the pages the pour gave it and the paper states every refusal.
    """
    out = list(pages)
    findings: list[Reason] = []
    for desk in editorial.desks:
        record = style.desk_row(desk.desk_id)
        if record is None or not desk.item_ids or not candidates(record):
            continue
        direction = _direction_of(editorial, style, desk.desk_id)
        chosen, choice_reasons = chosen_compositions(
            record, offers_of(desk, facts, style, directed=direction is not None)
        )
        findings.extend(choice_reasons)
        if not chosen:
            continue
        own = _own_pages(out, desk.desk_id)
        # A desk whose page the pour never made (the candidate that won was rebuilt by a
        # recipe) still gets the pages its row pays for, after the page that last names one of
        # its items: the composition is the desk's page, not a decoration on somebody else's.
        anchor = own[-1] if own else _mentions(out, desk)
        if not own and anchor is None:
            continue
        start = own[0] if own else int(anchor or 0)
        template = out[start]
        look = style.look(record.look) if record.look is not None else None
        palette = palette_for_look(style, look) if look is not None else template.palette
        section = record.section or template.section or desk.format
        out, slots = _budgeted(
            out,
            own,
            chosen,
            record,
            findings,
            desk_id=desk.desk_id,
            anchor=start,
            palette=palette,
            section=section,
        )
        if not slots:
            continue
        out = _draw(
            out,
            slots,
            desk=desk,
            record=record,
            facts=facts,
            style=style,
            frame=frame,
            palette=palette,
            section=section,
            findings=findings,
            editorial=editorial,
        )
        findings.append(
            Reason(
                kind="layout",
                code="desk.page_budget",
                params={
                    "desk": desk.desk_id,
                    "cap": page_budget(record),
                    "pages": sum(slot.count for slot in slots),
                },
            )
        )
    return _renumber(out), findings


def _mentions(pages: Sequence[Page], desk: DeskPlan) -> int | None:
    """The last page that names one of the desk's items: where its form takes its place.

    A desk's rows can land on another desk's page (the pour continues a rundown across a
    page break), so the place a desk's own pages stand is the last page that prints one of
    its items, and never the back matter: More and the colophon are the paper's, not a
    department's.
    """
    ids = set(desk.item_ids)
    found: int | None = None
    for index, page in enumerate(pages):
        if str(page.section or "") in ("more", "colophon", "contents", "cover"):
            continue
        if any(one.item_id in ids for one in page.primitives if one.item_id):
            found = index
    return found


def _own_pages(pages: Sequence[Page], desk_id: str) -> list[int]:
    """The pages this desk already owns, by its own link or by the desk its primitives name."""
    prefix = f"{desk_id}:"
    return [
        index
        for index, page in enumerate(pages)
        if page.desk == desk_id
        or any(str(one.group_id or "").startswith(prefix) for one in page.primitives)
    ]


def _blank(template: Page, *, desk_id: str, section: str, palette: Palette | None) -> Page:
    """A page the desk gains: its own furniture and its own ground, and nothing else."""
    return template.model_copy(
        update={
            "primitives": [one for one in template.primitives if one.role in FURNITURE],
            "stock": True,
            "palette": palette,
            "desk": desk_id,
            "section": section,
        }
    )


def _renumber(pages: Sequence[Page]) -> list[Page]:
    """`PagePlan`'s one rule, restated after a page is inserted: numbering runs 1..N in order."""
    out = [
        page if page.n == index else page.model_copy(update={"n": index})
        for index, page in enumerate(pages, start=1)
    ]
    return out


def _budgeted(
    pages: Sequence[Page],
    own: Sequence[int],
    forms: Sequence[DeskComposition],
    record: DeskRecord,
    findings: list[Reason],
    *,
    desk_id: str,
    anchor: int,
    palette: Palette | None,
    section: str,
) -> tuple[list[Page], list[Slot]]:
    """The compositions that fit the desk's budget, each with the pages it got; insert.

    Returns the paper (a page richer when a composition took one) and one `Slot` per placed
    composition. A composition the budget cannot reach states itself and draws nothing, so a
    page is never drawn over by one the desk's row did not pay for.
    """
    take = min(sum(one.pages for one in forms), page_budget(record))
    out = list(pages)
    # The desk's own pages come first; a composition that needs more takes the page after the
    # desk's last one, so the desk's pages stay together and no other desk's page is displaced.
    slots = list(own[:take])
    while len(slots) < take:
        at = (slots[-1] if slots else anchor) + 1
        template = out[max(0, at - 1)]
        out.insert(
            at,
            _blank(template, desk_id=desk_id, section=section, palette=palette),
        )
        # Every page after the insertion point is now one place further down the paper.
        slots = [index if index < at else index + 1 for index in slots]
        slots.append(at)
    placed: list[Slot] = []
    cursor = 0
    for one in forms:
        want = one.pages
        got = max(0, min(want, take - cursor))
        if got == 0:
            findings.append(
                Reason(
                    kind="layout",
                    code="desk.form_unplaced",
                    params={
                        "desk": desk_id,
                        "form": one.name,
                        "asked": want,
                        "budget": page_budget(record),
                    },
                )
            )
            continue
        if got < want:
            findings.append(
                Reason(
                    kind="layout",
                    code="desk.form_capped",
                    params={"desk": desk_id, "form": one.name, "asked": want, "got": got},
                )
            )
        spec = one.spec()
        if spec is not None:
            placed.append(
                Slot(
                    first=slots[cursor],
                    count=got,
                    name=one.name,
                    form=one.form,
                    spec=spec,
                    finding=_chosen_reason(one, desk_id),
                )
            )
        cursor += got
    return out, placed


def _chosen_reason(one: DeskComposition, desk_id: str) -> Reason:
    """The reason the page states for itself: which composition it is, and why it prints."""
    return Reason(
        kind="layout",
        code=CHOSEN,
        params={
            "desk": desk_id,
            "name": one.name,
            "form": one.form,
            "pages": one.pages,
            "preference": one.preference,
        },
    )


def _feature_page(
    slot: Slot,
    *,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    cuts: Mapping[str, object],
    plate: _PlateAsk,
) -> Drawn:
    """The desk's first page as a feature presentation."""
    from .feature_page import feature_page

    if not isinstance(slot.spec, FeatureSpec):
        return Drawn([], [])
    drawn = feature_page(
        style,
        facts,
        desk.item_ids,
        frame=frame,
        spec=slot.spec,
        cuts=cuts,  # type: ignore[arg-type]
        desk_id=desk.desk_id,
        tape=plate.tape,
        avoid_keys=plate.drawn_keys,
    )
    return Drawn(
        drawn.primitives,
        list(drawn.reasons),
        drawn.chosen,
        placed=(drawn.chosen,) if drawn.chosen else (),
    )


def _wall_page(
    slot: Slot,
    *,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    cuts: Mapping[str, object],
    plate: _PlateAsk,
) -> Drawn:
    """The desk's pages as a wall of screens sized by one fact."""
    from .wall import wall as draw_wall

    if not isinstance(slot.spec, WallSpec):
        return Drawn([], [])
    tape = [
        one
        for one in desk.item_ids
        if one != plate.taken and not _has_drawn_picture(facts, one, plate.drawn_keys)
    ]
    drawn = draw_wall(
        style,
        facts,
        dealt(tape, slot.count, plate.offset),
        box=content_box(frame),
        spec=slot.spec,
        cuts=cuts,  # type: ignore[arg-type]
        frame=frame,
        desk_id=desk.desk_id,
        share=(slot.count, plate.offset + 1),
    )
    return Drawn(drawn.primitives, list(drawn.reasons), placed=tuple(drawn.placed))


def _plate_page(
    slot: Slot,
    *,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    cuts: Mapping[str, object],
    plate: _PlateAsk,
) -> Drawn:
    """The page a designer wrote in the style's own boxes."""
    from .plate_page import plate_page as draw_plate

    if not isinstance(slot.spec, PlateSpec):
        return Drawn([], [])
    drawn = draw_plate(
        style,
        facts,
        desk.item_ids,
        spec=slot.spec,
        frame=frame,
        cuts=cuts,  # type: ignore[arg-type]
        desk_id=desk.desk_id,
        direction=plate.direction,
    )
    return Drawn(
        drawn.primitives,
        list(drawn.reasons),
        drawn.chosen,
        placed=(drawn.chosen,) if drawn.chosen else (),
    )


def _room_page(
    slot: Slot,
    *,
    desk: DeskPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    cuts: Mapping[str, object],
    plate: _PlateAsk,
) -> Drawn:
    """The desk's page as a room: the headline leads, breadth is a counted gauge (DK0554)."""
    from .topic_room import room as draw_room

    if not isinstance(slot.spec, RoomSpec):
        return Drawn([], [])
    drawn = draw_room(
        style,
        facts,
        desk.item_ids,
        box=content_box(frame),
        spec=slot.spec,
        frame=frame,
        topic=desk.name,
        desk_id=desk.desk_id,
        seated=plate.seated,
        palette=_look_palette(style, desk.desk_id),
        ledger_total=plate.ledger_total,
    )
    return Drawn(drawn.primitives, list(drawn.reasons), placed=tuple(drawn.placed))


#: How a composition's page is drawn, by the row's `form`. One row per procedure: a new
#: composition of an existing procedure is data; a new procedure is one function and one row.
PROCEDURES: dict[str, Callable[..., Drawn]] = {
    "feature": _feature_page,
    "wall": _wall_page,
    "plate": _plate_page,
    "room": _room_page,
}


def _draw(
    pages: list[Page],
    slots: Sequence[Slot],
    *,
    desk: DeskPlan,
    record: DeskRecord,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
    palette: Palette | None,
    section: str,
    findings: list[Reason],
    editorial: EditorialPlan | None = None,
) -> list[Page]:
    """Draw each placed composition into its own pages, over the desk's furniture.

    The page then carries its desk's own form marks (`compile_form_marks`), so a page a
    composition drew is a department's letterhead: before this, a desk page the route never drew
    printed with no marks at all (1 Dec, the YouTube feature and wall).
    """
    from .book import cuts_for

    out = pages
    cuts = cuts_for(style)
    direction = _direction_of(editorial, style, desk.desk_id)
    taken = ""
    seated: list[str] = []
    drop: set[int] = set()
    slot_pages = {slot.first + offset for slot in slots for offset in range(slot.count)}
    _cover_ids, cover_keys = _cover_drawn(pages, slot_pages)
    has_wall = any(slot.form == "wall" for slot in slots)
    for slot in slots:
        active_desk = desk.model_copy(
            update={"item_ids": [one for one in desk.item_ids if one not in set(seated)]}
        )
        for offset in range(slot.count):
            index = slot.first + offset
            page = out[index]
            kept = [
                one
                for one in page.primitives
                if one.role in FURNITURE
                and one.role != "folio"
                and not (one.item_id and one.item_id in desk.item_ids)
            ]
            procedure = PROCEDURES.get(slot.form)
            if procedure is None:
                findings.append(
                    Reason(
                        kind="layout",
                        code="desk.form_unknown",
                        params={"desk": desk.desk_id, "form": slot.form},
                    )
                )
                continue
            drawn = procedure(
                slot,
                desk=active_desk,
                facts=facts,
                style=style,
                frame=frame,
                cuts=cuts,
                plate=_PlateAsk(
                    offset=offset,
                    taken=taken,
                    direction=direction,
                    seated=tuple(seated),
                    tape=not (slot.form == "feature" and has_wall),
                    drawn_keys=frozenset(cover_keys),
                ),
            )
            taken = drawn.chosen or taken
            found = drawn.placed or ((drawn.chosen,) if drawn.chosen else ())
            seated.extend(one for one in found if one not in seated)
            printed = drawn.primitives
            if not printed:
                findings.extend(drawn.reasons)
                if any(one.role not in FURNITURE for one in page.primitives):
                    out[index] = page.model_copy(
                        update={"reasons": [*page.reasons, *drawn.reasons]}
                    )
                else:
                    drop.add(index)
                continue
            paper = any(one.params.get("ink") == "paper" for one in drawn.reasons)
            if direction is not None:
                printed = compile_form_marks(
                    direction,
                    printed,
                    facts,
                    ground=palette.paper if palette is not None else _plan_ground(style),
                    night=house_night(style),
                )
            foot = (
                folio(
                    style,
                    editorial,
                    frame,
                    page.n,
                    cuts=cuts,
                    section=desk.name,
                    cover=page.role == "cover",
                )
                if editorial is not None
                else [one for one in page.primitives if one.role == "folio"]
            )
            out[index] = page.model_copy(
                update={
                    "primitives": [*kept, *printed, *foot],
                    # A page that states its ink as the paper's prints in daylight (room.ledger).
                    "stock": page.stock if paper else record.stock or page.stock,
                    "palette": page.palette if paper else palette,
                    "desk": desk.desk_id,
                    "section": section,
                    "finding": slot.finding or page.finding,
                    # A form's reasons are the page's own choices (GAP-51): the page states
                    # them, so a finding carries its sheet and the colophon can name it.
                    "reasons": [*page.reasons, *drawn.reasons],
                    # The stories the form printed are the page's features: the critic's `once`
                    # counts a story the page states, so a form page's own prints are counted.
                    "feats": list(dict.fromkeys([*_feats_of(printed), *found])),
                }
            )
    return [page for index, page in enumerate(out) if index not in drop]


def _has_drawn_picture(
    facts: Mapping[str, ItemFacts], item_id: str, drawn_keys: frozenset[str]
) -> bool:
    item = facts.get(item_id)
    picture = item.picture if item is not None else None
    return picture is not None and bool(picture.url) and src_key(picture.url) in drawn_keys


def _cover_drawn(pages: Sequence[Page], slot_pages: set[int]) -> tuple[set[str], set[str]]:
    """The stories and picture keys already printed outside the desk's own form pages."""
    stories: set[str] = set()
    keys: set[str] = set()
    for index, page in enumerate(pages):
        if index in slot_pages or page.role != "cover":
            continue
        for one in page.primitives:
            if one.type == "picture" and one.src:
                keys.add(src_key(one.src))
            for value in (one.item_id, one.picture_item_id):
                if value:
                    stories.add(value)
            group = str(one.group_id or "")
            if group.startswith("pairing:"):
                stories.add(group.split(":", 1)[1])
        stories.update(page.feats)
    return stories, keys


def _look_palette(style: Style, desk_id: str) -> Palette | None:
    """The palette of the Look the desk's row states: the inks a form's photograph is toned in."""
    record = style.desk_row(desk_id)
    look = style.look(record.look) if record is not None and record.look else None
    return palette_for_look(style, look) if look is not None else None


def _feats_of(printed: Sequence[Primitive]) -> list[str]:
    """The stories a form printed in full, in print order; a tape only points at the wall's."""
    return list(
        dict.fromkeys(
            one.item_id
            for one in printed
            if one.item_id and "tape" not in str(one.group_id or "").split(":")[:2]
        )
    )


def _plan_ground(style: Style) -> str:
    """The paper a page prints on when the page states no palette of its own."""
    look = style.chosen_look()
    if look is None:
        return "#ffffff"
    return palette_for_look(style, look).paper


def content_box(frame: Frame) -> tuple[int, int, int, int]:
    """The page's content area: the one box a page procedure draws inside."""
    return (
        frame.margin_left_px,
        frame.margin_top_px,
        frame.content_px,
        frame.height_px - frame.margin_top_px - frame.margin_bottom_px,
    )


def dealt(ids: Sequence[str], count: int, offset: int) -> list[str]:
    """The share of the tape one of a form's pages shows: the desk's own order, dealt evenly."""
    if count <= 1:
        return list(ids)
    size = -(-len(ids) // count)
    return list(ids[offset * size : (offset + 1) * size])
