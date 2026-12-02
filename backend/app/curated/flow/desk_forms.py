"""A desk's stated forms take the pages its budget allows (D154, ADR-0121).

A desk row states its **forms** — a feature page, a wall of screens — and each form states the
pages it needs (`pages`, default 1). The desk's `page_cap` is the budget every one of those pages
is counted against: the same count `flow/reading_front.py` and `flow/compose_settle.py` read, so
the paper's page count follows one data row. Nothing here names a desk, a section or a source.

The procedure, once for every desk:

1. **Read the forms** the row states, in the row's own order.
2. **Count the pages** they ask for against the budget: a form gets whole pages, and a form the
   budget cannot reach is not placed — it states itself (`desk.form_unplaced`) and no page is
   drawn over or invented above the cap.
3. **Give every page to a form.** The desk's own pages come first; a form that needs one more
   takes the page after the desk's last, and every page after it is renumbered, so `PagePlan`'s
   one rule (numbers run 1..N) holds on the paper the reader draws.
4. **Draw the form** into its page, over the desk's own furniture (its folio, its running head),
   on the desk's Look: the page states its ground, its desk and its section, because the reader
   paints a stock page from the page's own palette.

A form draws in **page space** (see `flow/page_parts.py`): the primitives it returns are the ones
the reader draws, already inside the frame's margins.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import DeskRecord, FeatureSpec, WallSpec
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Page, Palette
from app.curated.contracts.style import Frame, Style

from .plan import palette_for_look

#: The furniture a page keeps when a form draws over it: its folio and its credit line.
FURNITURE = frozenset({"credit", "folio"})


@dataclass(frozen=True)
class Slot:
    """One placed form: the page it starts at, how many pages it got, its row and its spec."""

    first: int
    count: int
    name: str
    spec: FeatureSpec | WallSpec


def stated_forms(record: DeskRecord) -> list[tuple[str, FeatureSpec | WallSpec]]:
    """The forms a desk row states, in the row's own order: `feature` then `wall` today.

    The order is the order the paper prints them, so a row that states a feature page prints it
    before the wall that follows it. A new form joins this tuple and nothing else changes.
    """
    out: list[tuple[str, FeatureSpec | WallSpec]] = []
    if record.feature is not None:
        out.append(("feature", record.feature))
    if record.wall is not None:
        out.append(("wall", record.wall))
    return out


def pages_of(spec: FeatureSpec | WallSpec) -> int:
    """The pages one form asks for: its row's `pages`, one when the row states none."""
    return max(1, int(getattr(spec, "pages", 1) or 1))


def desk_forms(
    pages: Sequence[Page],
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
    frame: Frame,
) -> tuple[list[Page], list[Reason]]:
    """Give every desk that states a form the pages its budget allows, and draw the forms."""
    out = list(pages)
    findings: list[Reason] = []
    for desk in editorial.desks:
        record = style.desk_row(desk.desk_id)
        if record is None:
            continue
        forms = stated_forms(record)
        if not forms or not desk.item_ids:
            continue
        own = _own_pages(out, desk.desk_id)
        # A desk whose page the pour never made (the candidate that won was rebuilt by a
        # recipe) still gets the pages its row pays for, after the page that last names one of
        # its items: the form is the desk's page, not a decoration on somebody else's.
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
            forms,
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
        )
        findings.append(
            Reason(
                kind="layout",
                code="desk.page_budget",
                params={
                    "desk": desk.desk_id,
                    "cap": _cap(record),
                    "pages": sum(slot.count for slot in slots),
                },
            )
        )
    return _renumber(out), findings


def _cap(record: DeskRecord) -> int:
    """The desk's page budget: its row's `page_cap`, one when it states none."""
    return max(1, record.page_cap or 1)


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
    forms: Sequence[tuple[str, FeatureSpec | WallSpec]],
    record: DeskRecord,
    findings: list[Reason],
    *,
    desk_id: str,
    anchor: int,
    palette: Palette | None,
    section: str,
) -> tuple[list[Page], list[Slot]]:
    """The forms that fit the desk's budget, each with the pages it got; insert what it needs.

    Returns the paper (a page richer when a form took one) and one `Slot` per placed form. A
    form the budget cannot reach states itself and draws nothing, so a page is never drawn over
    by a form the desk's row did not pay for.
    """
    take = min(sum(pages_of(spec) for _name, spec in forms), _cap(record))
    out = list(pages)
    # The desk's own pages come first; a form that needs more takes the page after the desk's
    # last one, so the desk's pages stay together and no other desk's page is displaced.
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
    for name, spec in forms:
        want = pages_of(spec)
        got = max(0, min(want, take - cursor))
        if got == 0:
            findings.append(
                Reason(
                    kind="layout",
                    code="desk.form_unplaced",
                    params={
                        "desk": desk_id,
                        "form": name,
                        "asked": want,
                        "budget": _cap(record),
                    },
                )
            )
            continue
        if got < want:
            findings.append(
                Reason(
                    kind="layout",
                    code="desk.form_capped",
                    params={"desk": desk_id, "form": name, "asked": want, "got": got},
                )
            )
        placed.append(Slot(first=slots[cursor], count=got, name=name, spec=spec))
        cursor += got
    return out, placed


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
) -> list[Page]:
    """Draw each placed form into its own pages, over the desk's furniture."""
    from .feature_page import feature_page
    from .wall import wall as draw_wall

    out = pages
    feature: str = ""
    for slot in slots:
        for offset in range(slot.count):
            index = slot.first + offset
            page = out[index]
            kept = [
                one
                for one in page.primitives
                if one.role in FURNITURE and not (one.item_id and one.item_id in desk.item_ids)
            ]
            if slot.name == "feature" and isinstance(slot.spec, FeatureSpec):
                drawn = feature_page(
                    style,
                    facts,
                    desk.item_ids,
                    frame=frame,
                    spec=slot.spec,
                    cuts={},
                    desk_id=desk.desk_id,
                )
                printed = drawn.primitives
                feature = drawn.chosen or feature
                findings.extend(drawn.reasons)
            elif slot.name == "wall" and isinstance(slot.spec, WallSpec):
                tape = [one for one in desk.item_ids if one != feature]
                drawn_wall = draw_wall(
                    style,
                    facts,
                    dealt(tape, slot.count, offset),
                    box=content_box(frame),
                    spec=slot.spec,
                    cuts={},
                    frame=frame,
                    desk_id=desk.desk_id,
                    share=(slot.count, offset + 1),
                )
                printed = drawn_wall.primitives
                findings.extend(drawn_wall.reasons)
            else:
                findings.append(
                    Reason(
                        kind="layout",
                        code="desk.form_unknown",
                        params={"desk": desk.desk_id, "form": slot.name},
                    )
                )
                continue
            out[index] = page.model_copy(
                update={
                    "primitives": [*kept, *printed],
                    "stock": record.stock or page.stock,
                    "palette": palette,
                    "desk": desk.desk_id,
                    "section": section,
                }
            )
    return out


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
