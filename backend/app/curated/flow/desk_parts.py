"""Reusable page parts a section row declares (contracts/page_parts.py, ADR-0121).

A section row states `page_parts`: boxes of style primitives any section, subsection or
custom section may declare with data alone. Each part draws on the pages the section owns,
after its page procedure, bound to the page's own items whose typed facts resolve every slot
the part names. Distinct slot answers on a page are bound in print order, so two episodes of
one show print one spine and a second part takes the next show; no line here names a
section, source or item.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import PagePart
from app.curated.contracts.editorial import DeskPlan, EditorialPlan
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Page, PagePlan, Primitive, PrimitiveRef
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .block_parts import SLOT, BlockContext
from .composition_effects import compile_effects
from .composition_facts import series_cover
from .cut_tables import cuts_for
from .desk_forms import _direction_of, _own_pages
from .measure.block_layout import leaves, render_primitives
from .plate_page import part_values, usable


def apply(
    plan: PagePlan,
    editorial: EditorialPlan,
    facts: Mapping[str, ItemFacts],
    style: Style,
) -> PagePlan:
    """Draw every section's declared page parts on the pages that section owns."""
    frame = next((one for one in style.frames if one.frame_id == plan.frame_id), None)
    if frame is None:
        return plan
    pages = list(plan.pages)
    findings = list(plan.findings)
    changed = False
    cuts = cuts_for(style)
    for desk in editorial.desks:
        record = style.desk_row(desk.desk_id)
        if record is None or not record.page_parts or not desk.item_ids:
            continue
        own = _own_pages(pages, desk.desk_id)
        if not own:
            continue
        direction = _direction_of(editorial, style, desk.desk_id)
        for index in own:
            page = pages[index]
            items = _page_items(page, desk, facts)
            extra: list[Primitive] = []
            reasons: list[Reason] = []
            for number, part in enumerate(record.page_parts):
                chosen = _bind(part, items, style, desk.desk_id)
                if chosen is None:
                    continue
                item, values = chosen
                box = part.box.get(frame.frame_id)
                if box is None:
                    continue
                drawn, part_reasons = _render(
                    part,
                    box,
                    values,
                    item,
                    number,
                    style=style,
                    frame=frame,
                    cuts=cuts,
                    desk_id=desk.desk_id,
                    direction=direction,
                )
                if not drawn:
                    continue
                extra.extend(drawn)
                findings.extend(part_reasons)
                reason = Reason(
                    kind="layout",
                    code="page.part",
                    params={
                        "desk": desk.desk_id,
                        "part": number,
                        "item": item.item_id if item is not None else "",
                        "frame": frame.frame_id,
                    },
                )
                reasons.append(reason)
                findings.append(reason)
            if not extra:
                continue
            changed = True
            pages[index] = page.model_copy(
                update={
                    "primitives": [*page.primitives, *extra],
                    "reasons": [*page.reasons, *reasons],
                }
            )
    if not changed:
        return plan
    return plan.model_copy(
        update={
            "pages": pages,
            "reading_order": [
                PrimitiveRef(page_n=page.n, index=index)
                for page in pages
                for index in range(len(page.primitives))
            ],
            "findings": findings,
        }
    )


def _page_items(page: Page, desk: DeskPlan, facts: Mapping[str, ItemFacts]) -> list[ItemFacts]:
    """The desk's own items this page prints, in the page's print order."""
    out: list[ItemFacts] = []
    seen: set[str] = set()
    for primitive in page.primitives:
        item_id = primitive.item_id or primitive.picture_item_id
        if item_id is None or item_id in seen:
            continue
        if item_id not in desk.item_ids or item_id not in facts:
            continue
        seen.add(item_id)
        out.append(facts[item_id])
    return out


def _values(style: Style, item: ItemFacts, desk_id: str) -> dict[str, str]:
    return part_values(style, list(item.entries), desk_id)


def _slots(part: PagePart) -> tuple[str, ...]:
    keys: set[str] = set()
    for primitive in leaves(part.primitives):
        if primitive.text:
            keys.update(match[1:-1] for match in SLOT.findall(primitive.text))
    return tuple(sorted(keys))


def _bind(
    part: PagePart,
    items: Sequence[ItemFacts],
    style: Style,
    desk_id: str,
) -> tuple[ItemFacts | None, dict[str, str]] | None:
    """The item and words a part binds to, by its distinct slotted answers on the page."""
    keys = _slots(part)
    if not keys and not items:
        return None, part_values(style, [], desk_id)
    seen: list[tuple[str, ...]] = []
    for item in items:
        values = _values(style, item, desk_id)
        if any(not values.get(key) for key in keys):
            continue
        signature = tuple(values[key] for key in keys)
        if signature in seen:
            continue
        seen.append(signature)
        if len(seen) - 1 == part.item_index:
            return item, values
    return None


def _render(
    part: PagePart,
    box: tuple[int, int, int, int],
    values: Mapping[str, str],
    item: ItemFacts | None,
    number: int,
    *,
    style: Style,
    frame: Frame,
    cuts: Mapping[str, Cut],
    desk_id: str,
    direction: FormDirection | None,
) -> tuple[list[Primitive], list[Reason]]:
    entry: Entry | None = item.entries[0] if item is not None and item.entries else None
    picture = (
        item.picture
        if item is not None and usable(item)
        else series_cover([item], list(item.entries))
        if item is not None
        else None
    )
    ctx = BlockContext(
        values=dict(values),
        item=item,
        picture=picture,
        type_scale=frame.type_scale,
        frame_id=frame.frame_id,
    )
    reasons: list[Reason] = []
    drawn = render_primitives(
        style,
        list(part.primitives),
        ctx,
        box[2],
        cuts,
        box=box,
        findings=reasons,
    )
    out: list[Primitive] = []
    group = f"desk:{desk_id}:part:{number}"
    for one in drawn.parts:
        if one.source is None:
            continue
        primitive = compile_effects(
            one.source,
            one,
            style=style,
            direction=direction,
            frame=frame,
            entry=entry,
            desk_id=desk_id,
        )
        out.append(primitive.model_copy(update={"group_id": group}))
    return out, reasons
