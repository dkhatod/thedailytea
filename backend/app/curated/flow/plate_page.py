"""A page a designer wrote: boxes of style primitives, poured at the frame's own boxes.

ADR-0122's proof is that an art move costs a style row, not engine code, and the atelier plate
is that proof's page: one AniList cover becomes a manga page, its panels, camera shots, cut-out,
screentone, spine and numeral all stated in `blocks.json`. This module is the one procedure that
prints such a page as a **desk's page** — the missing half, because until now the atelier was
reachable only from the lane tool `scripts/showcase_png.py`.

The contract is the block's own: every primitive of the named block states its `box` per frame
(`contracts/block_language.py::Primitive.box`) in **page space**, and every part is measured by
`flow/block_layout.render_primitives` and turned into a plan primitive by
`flow/composition_effects.compile_effects` — the composer's own two functions, so the plate
learns nothing new and a new hand-drawn page is a block in `blocks.json`.

Nothing here names a desk, a block, a section or a composition. `PlateSpec` names the block.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import PlateSpec
from app.curated.contracts.facts import Entry, ItemFacts
from app.curated.contracts.form_grammar import FormDirection
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .blocks import BlockContext
from .composition_effects import compile_effects
from .composition_facts import series_cover, title_of
from .measure.block_layout import render_primitives


@dataclass(frozen=True)
class Plate:
    """What one plate measured and drew: its page, the item it took, and its reasons."""

    primitives: list[Primitive] = field(default_factory=list)
    chosen: str = ""
    reasons: list[Reason] = field(default_factory=list)


def plate_page(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    spec: PlateSpec,
    frame: Frame,
    cuts: Mapping[str, Cut],
    desk_id: str = "",
    direction: FormDirection | None = None,
) -> Plate:
    """The plate's page: the block's boxes, poured for the desk item that offers the words.

    The item is the one at `spec.item_index` in the desk's own order (a plate is one page about
    one thing — the atelier's one cover, four shots). A plate with no item draws nothing and
    states why, so the page falls back to the next composition rather than printing an empty box.
    """
    items = [facts[one] for one in ids if one in facts]
    if direction is None or not items or spec.item_index >= len(items):
        return Plate(
            reasons=[
                Reason(
                    kind="limit",
                    code="plate.unavailable",
                    params={
                        "desk": desk_id,
                        "items": len(items),
                        "direction": direction is not None,
                    },
                )
            ]
        )
    # The material offers (ADR-0121 item 1): a plate is one page about ONE thing, so it takes
    # the item that can print the page — one with a picture, then one with an entry to name —
    # and `item_index` chooses among those, so the row asks for the second-richest and gets it.
    offering = (
        [one for one in items if one.entries and _usable(one)]
        or [one for one in items if one.entries]
        or items
    )
    if spec.item_index >= len(offering):
        return Plate(
            reasons=[
                Reason(
                    kind="limit",
                    code="plate.unavailable",
                    params={"desk": desk_id, "items": len(offering), "want": spec.item_index},
                )
            ]
        )
    item = offering[spec.item_index]
    entry = item.entries[0] if item.entries else None
    # The art is the franchise's own cover, not only this item's: an airing row states the
    # show's words and a sibling row states its cover, and `composition_facts.series_cover`
    # is the one rule that already answers which cover a franchise offers (ADR-0121 item 1).
    picture = item.picture if _usable(item) else series_cover(list(items), list(item.entries))
    ctx = BlockContext(
        values=_values(style, list(item.entries), desk_id),
        item=item,
        picture=picture,
        frame_id=frame.frame_id,
    )
    reasons: list[Reason] = []
    primitives: list[Primitive] = []
    for index, one in enumerate(spec.parts):
        box = one.box.get(frame.frame_id)
        if box is None:
            reasons.append(
                Reason(
                    kind="limit",
                    code="plate.box_absent",
                    params={"desk": desk_id, "part": index, "frame": frame.frame_id},
                )
            )
            continue
        drawn = render_primitives(
            style,
            list(one.primitives),
            ctx,
            box[2],
            cuts,
            box=(
                box[0] - frame.margin_left_px,
                box[1] - frame.margin_top_px,
                box[2],
                box[3],
            ),
            findings=reasons,
        )
        for part in drawn.parts:
            if part.source is None:
                continue
            primitive = compile_effects(
                part.source,
                part,
                style=style,
                direction=direction,
                frame=frame,
                entry=entry,
                desk_id=desk_id,
            )
            primitives.append(
                primitive.model_copy(
                    update={
                        "x_px": primitive.x_px + frame.margin_left_px,
                        "y_px": primitive.y_px + frame.margin_top_px,
                    }
                )
            )
    return Plate(primitives=primitives, chosen=item.item_id, reasons=reasons)


def _usable(item: ItemFacts) -> bool:
    """Whether this item's own picture can print at all: unrefused and holding real pixels.

    ADR-0121 item 1: a picture states what it can give. Ingest states a file it could not fetch
    as `missing_file`, and a plate draws none of it — so the plate asks the night for the item
    whose picture lives rather than printing five empty frames from one that does not.
    """
    picture = item.picture
    if picture is None or not (picture.url or "").strip():
        return False
    return of(picture).affordance.refusal is None


def _values(style: Style, entries: Sequence[Entry], desk_id: str) -> dict[str, str]:
    """The words a plate block may state, from the desk's own item and the style's labels.

    The same slot names every block already uses (`{entry.series}`, `{entry.episode}`,
    `{entry.native}`, `{label.paper.name}`), resolved from typed facts and never from a payload.
    A plate that states a slot the item does not carry prints nothing there and says so through
    its block's own finding, so an absent native title is never an empty box with a rule round it.
    """
    record = style.desk_row(desk_id)
    words: dict[str, object] = {
        "label.paper.name": style.labels.get("paper.name", ""),
        "route.desk": record.name if record is not None else "",
    }
    # One slot, one answer: the first of the desk item's entries that states the fact, so a
    # band whose latest episode states the studio and whose first states only the number still
    # prints both. A fact no entry states is absent, and the block says so rather than guessing.
    if entries:
        first = entries[0]
        words.update(
            {
                "entry.series": title_of(first),
                "entry.episode": first.episode if first.episode is not None else "",
                "entry.native": next((e.titles.native for e in entries if e.titles.native), ""),
                "entry.studio": next((e.studio for e in entries if e.studio), ""),
                "entry.deck": next(
                    (
                        e.airs_at.strftime("%A %-d %B · %H:%M")
                        for e in entries
                        if e.airs_at is not None
                    ),
                    "",
                ),
            }
        )
    return {key: str(value) for key, value in words.items() if value not in ("", None)}
