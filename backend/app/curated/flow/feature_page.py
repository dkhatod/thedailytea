"""A desk's first page as a feature presentation (D154): a full-bleed still and a film title.

The strongest video of the night is the page: its still across the measure, its title cut as a
film title in the condensed face, its running time as a screen's on-screen display, its channel
as `CH 03 · NAME`, and the rest of the tape as a strip of frames that runs off the page edge.
Nothing here names a desk or a source: a desk row states a `FeatureSpec`
(`contracts/desk_records.py`), and the same procedure prints a moodboard's key plate later.

The strongest frame is chosen by **picture strength and rank together** — a two-minute talking
head at rank 1 is not the night's strongest photograph — and the weights are the desk row's
data (`sharpness_weight`, `rank_weight`), not constants here.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.desk_records import FeatureSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_crop_rules import subject_trust
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .form_primitives import _text
from .stills import still_of, survives, weight_of

#: The title's own room: it may set between these sizes and never below the body floor.
TITLE_FLOOR_PX = 34
TITLE_CEIL_PX = 132
KICKER_PX = 11
OSD_PX = 30


@dataclass(frozen=True)
class Feature:
    """What the feature page drew: its parts, the video it chose and why."""

    primitives: list[Primitive] = field(default_factory=list)
    chosen: str = ""
    reasons: list[Reason] = field(default_factory=list)


def strongest(
    items: Sequence[ItemFacts], *, sharpness_weight: float = 0.6, rank_weight: float = 0.4
) -> tuple[ItemFacts, dict[str, JsonScalar]]:
    """The frame that earns the page: measured sharpness and the desk's rank, weighted.

    One procedure for every page that crowns a picture (the desk's page here, the proof
    sheet's print in `flow.proof_sheet`); each caller states its own weights, so a change to
    the desk's row moves the desk's page and leaves the sheet's print where it was.
    """
    best = items[0]
    best_score = -1.0
    fields: dict[str, JsonScalar] = {}
    for index, item in enumerate(items):
        capacity = of(item.picture).capacity if item.picture is not None else None
        sharpness = capacity.sharpness if capacity is not None else None
        rank = round(1 - index / max(1, len(items) - 1), 3)
        score = round(
            sharpness_weight * (sharpness or 0.0) + rank_weight * rank,
            3,
        )
        if score > best_score:
            best, best_score = item, score
            fields = {
                "sharpness": round(sharpness, 3) if sharpness is not None else "unstated",
                "rank": index + 1,
                "score": score,
            }
    return best, fields


def _earns_bleed(item: ItemFacts) -> bool:
    """Whether a still may bleed four edges (art-direction §5: full bleed is earned).

    A still earns the bleed when the crop law trusts its subject and its envelope survives the
    page's own shape. An offer with **unmeasured** lettering is refused: unknown never earns a
    bleed, because a title card printed edge to edge is a poster of somebody else's frame.
    """
    picture = item.picture
    if picture is None:
        return False
    trust = subject_trust(picture)
    if not trust.trusted or trust.why == "words":
        return False
    still = still_of(item)
    if still is None:
        return False
    return survives((0, 0, 794, 696), still, 2.2)


def _fitted_lines(text: str, width: int, size: int, cut: str, *, limit: int) -> list:
    """A display title's lines, each with its TRUE drawn width, at most `limit` of them.

    `form_primitives._lines` clamps a line's recorded width to the measure, so a fit loop that
    reads it can never see an overflow — the 1 Dec title clipped at the right edge with a green
    test. This measures with the same metrics the reader draws and keeps the width honest; the
    falsifier reads the same function.
    """
    from app.curated.typeset import break_lines

    from .form_primitives import _cut

    rows = break_lines(text, _cut(cut), size, width)
    if len(rows) > limit:
        rows = rows[:limit]
    return [TextLine(text=row.text, width_px=round(row.width_px)) for row in rows]


def _clock(minutes: float) -> str:
    """A running time as a screen states it: hours and minutes, never a fake second."""
    whole = int(minutes)
    hours, rest = divmod(whole, 60)
    return f"{hours}:{rest:02d}" if hours else f"{rest}:00"


def feature_page(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    frame: Frame,
    spec: FeatureSpec,
    cuts: Mapping[str, Cut],
    desk_id: str = "",
) -> Feature:
    """The desk's page: the strongest frame full bleed, its title, and the tape as a strip."""
    items = [facts[one] for one in ids if one in facts and facts[one].picture is not None]
    if not items:
        return Feature()
    # The bleed ask: a still that survives four-edge bleed, and never a title card, a logo or a
    # picture whose words are its subject (art-direction §5: a title card is framed as an object).
    bleedable = [one for one in items if _earns_bleed(one)]
    refused = [one for one in items if one not in bleedable]
    chosen, fields = strongest(bleedable or items)
    type_led = not bleedable
    box_left = frame.margin_left_px
    box_top = frame.margin_top_px
    width = frame.content_px
    height = frame.height_px - frame.margin_top_px - frame.margin_bottom_px
    strip_h = int(height * spec.strip_share)
    reasons = [
        Reason(
            kind="layout",
            code="feature.chosen",
            params={"item": chosen.item_id, **fields, "bleed": not type_led},
        )
    ]
    if type_led:
        reasons.append(
            Reason(
                kind="layout",
                code="feature.type_led",
                params={"reason": "no still survives the bleed", "items": len(items)},
            )
        )
    elif refused:
        # Full bleed is earned: the pictures it refused say which fact refused them.
        for one in refused[:3]:
            trust = subject_trust(one.picture)  # type: ignore[arg-type]
            reasons.append(
                Reason(
                    kind="layout",
                    code="feature.bleed_unearned",
                    params={
                        "item": one.item_id,
                        "why": trust.why or "unmeasured",
                    },
                )
            )
    out: list[Primitive] = []
    picture = chosen.picture
    if picture is None:  # chosen is always a pictured item; the guard keeps the type honest
        return Feature(reasons=reasons)
    capacity = of(picture).capacity
    native = capacity.px_w or width
    native_h = capacity.px_h or round(native * 9 / 16)
    # The tape strip takes the page's foot; the title and the still share the room above it.
    strip_h = max(120, min(260, int(height * spec.strip_share)))
    strip_top = frame.height_px - frame.margin_bottom_px - strip_h
    # The film title's face is a token row the desk names (`FeatureSpec.title_type`), so a
    # second desk sets its own display and no page procedure names a font.
    title_cut = _cut_of(style, spec.title_type, fallback="feature-title")
    osd_cut = _cut_of(style, spec.osd_type, fallback="label")
    meta_cut = _cut_of(style, spec.meta_type, fallback="label")
    usable = max(1, int(width * spec.title_fit_share))
    size = TITLE_CEIL_PX
    lines: list = []
    wanted = " ".join((chosen.title or "").split())
    floor = spec.title_floor_px
    while size > floor:
        lines = _fitted_lines(
            chosen.title or "", usable, size, title_cut, limit=spec.title_max_lines
        )
        if (
            lines
            and all(one.width_px <= usable for one in lines)
            and " ".join(one.text for one in lines) == wanted
        ):
            break
        size -= 2
    if " ".join(one.text for one in lines) != wanted:
        # A title never prints a prefix of itself (art-direction poster rule): if the floor and
        # the line cap cannot hold the whole phrase, the title takes the lines it needs.
        size = floor
        lines = _fitted_lines(
            chosen.title or "", usable, size, title_cut, limit=spec.title_max_lines + 3
        )
    title_h = int(size * 1.05) * max(1, len(lines))
    band_h = KICKER_PX + 10 + title_h + 8 + OSD_PX + 20
    band_top = strip_top - band_h
    reasons.append(
        Reason(
            kind="layout",
            code="feature.title_fit",
            params={"size": size, "lines": len(lines), "chars": len(chosen.title or "")},
        )
    )
    # The still: a bleed when the bleed is earned, and otherwise an OBJECT framed whole at its
    # own aspect in the room above the band — never a slice of a card whose words are its art.
    density = spec.density or _house_density(style)
    rendition = round(native / density)
    room_w = max(80, round((band_top - box_top - 24) * native / native_h))
    share = round(width * spec.card_max_share)
    if type_led:
        wide = max(80, min(rendition, room_w, share))
        still_w, still_h = wide, round(wide * native_h / native)
        still_x = box_left + (width - still_w) // 2
        still_y = max(box_top, band_top - still_h - 36)
    else:
        wide = min(rendition, width)
        still_w = width
        still_h = max(int(height * 0.62), round(width * native_h / native))
        still_x, still_y = 0, 0
    reasons.append(
        Reason(
            kind="layout",
            code="feature.card_fit",
            params={
                "px": still_w,
                "bleed": not type_led,
                "rendition": native,
                "density": density,
                "room": room_w,
                "share": share,
                "native_px": native,
                "native_h_px": native_h,
            },
        )
    )
    out.append(
        Primitive(
            type="picture",
            role="picture",
            x_px=still_x,
            y_px=still_y,
            w_px=still_w,
            h_px=still_h,
            src=picture.url,
            alt=picture.label or chosen.title,
            picture_item_id=chosen.item_id,
            item_id=chosen.item_id,
            group_id=f"feature:{chosen.item_id}",
        )
    )
    # The band: the dark the title card stands on, and the words it carries.
    out.append(
        Primitive(
            type="rule",
            role="rule",
            x_px=0,
            y_px=band_top,
            w_px=frame.width_px,
            h_px=band_h + 8,
            tone="stock",
        )
    )
    cursor = band_top + 10
    out.append(
        _place(
            _text(
                "label",
                style.labels.get(spec.kicker, "Tonight's feature presentation"),
                x=0,
                y=0,
                w=width,
                h=KICKER_PX + 3,
                size=KICKER_PX,
                cut=style.types["label"].cut,
                tone="accent",
                caps=True,
                tracking=2.0,
            ),
            x=box_left,
            y=cursor,
        )
    )
    cursor += KICKER_PX + 8
    out.append(
        _place(
            _text(
                "title",
                " ".join(one.text for one in lines),
                x=0,
                y=0,
                w=width,
                h=title_h,
                size=size,
                cut=title_cut,
                lines=list(lines),
                tone="chalk",
                caps=True,
            ),
            x=box_left,
            y=cursor,
        )
    )
    cursor = band_top + band_h - OSD_PX - 12
    # The on-screen display and the channel: in the band, under the title, never over the art.
    minutes = weight_of(chosen, "facts.length")
    out.append(
        _place(
            _text(
                "label",
                _clock(minutes),
                x=0,
                y=0,
                w=width,
                h=OSD_PX + 4,
                size=OSD_PX,
                cut=osd_cut,
                tone="chalk",
                caps=True,
                tracking=3.0,
            ),
            x=box_left,
            y=cursor,
        )
    )
    name = (getattr(chosen.creator, "name", "") or chosen.outlet or "").upper()
    out.append(
        _place(
            _text(
                "label",
                spec.channel_word.format(number=3, name=name),
                x=0,
                y=0,
                w=width - OSD_PX * 4,
                h=KICKER_PX + 3,
                size=KICKER_PX,
                cut=meta_cut,
                tone="accent",
                caps=True,
                tracking=2.0,
            ),
            x=box_left + OSD_PX * 5,
            y=cursor + 8,
        )
    )
    # The tape: one strip at the page's foot, its frames fitted to the measure, each label on
    # its own frame's foot inside the measure.
    rests = [one for one in items if one.item_id != chosen.item_id]
    floor = spec.strip_floor_px.get(frame.frame_id, 120)
    frames = min(len(rests), max(1, width // (floor + 6)))
    if frames:
        frame_w = (width - (frames - 1) * 6) // frames
        for index, item in enumerate(rests[:frames]):
            out.extend(
                _strip_frame(
                    style,
                    item,
                    x=box_left + index * (frame_w + 6),
                    y=strip_top,
                    w=frame_w,
                    h=strip_h - 26,
                    weight=weight_of(item, "facts.length"),
                    cut=style.types["row-meta"].cut,
                )
            )
        reasons.append(
            Reason(
                kind="layout",
                code="feature.strip_fits",
                params={"frames": frames, "floor_px": floor, "px": frame_w},
            )
        )
    return Feature(primitives=out, chosen=chosen.item_id, reasons=reasons)


def _cut_of(style: Style, name: str, *, fallback: str) -> str:
    """The cut a type row names, or the fallback row's: a face is never written in code here."""
    row = style.types.get(name) or style.types[fallback]
    return row.cut


def _house_density(style: Style) -> float:
    """The CSS px a rendition prints at per source px: the style's own row, 1.0 when unstated."""
    for owner in ("pictures", "picture"):
        rules = getattr(style, owner, None)
        value = getattr(rules, "density", None) if rules is not None else None
        if isinstance(value, int | float) and value > 0:
            return float(value)
    return 1.0


def _place(one: Primitive, *, x: int, y: int) -> Primitive:
    return one.model_copy(update={"x_px": max(0, x), "y_px": max(0, y)})


def _strip_frame(
    style: Style,
    item: ItemFacts,
    *,
    x: int,
    y: int,
    w: int,
    h: int,
    weight: float,
    cut: str,
) -> list[Primitive]:
    """One frame of the tape strip: its still, and its running time on the frame."""
    picture = item.picture
    if picture is None:
        return []
    capacity = of(picture).capacity
    native = capacity.px_w or w
    native_h = capacity.px_h or round(w * 9 / 16)
    native_w = native
    drawn = min(w, native)
    # A frame of the tape keeps its still's own shape: the strip is a row of frames, not a row
    # of boxes each still is cropped into.
    frame_h = max(1, min(h, round(drawn * native_h / native_w)))
    return [
        Primitive(
            type="picture",
            role="picture",
            x_px=max(0, x),
            y_px=max(0, y),
            w_px=max(1, drawn),
            h_px=frame_h,
            src=picture.url,
            alt=picture.label or item.title,
            picture_item_id=item.item_id,
            item_id=item.item_id,
            group_id=f"tape:{item.item_id}",
        ),
        _place(
            _text(
                "label",
                _clock(weight),
                x=0,
                y=0,
                w=max(1, drawn - 8),
                h=14,
                size=10,
                cut=cut,
                tone="chalk",
                align="right",
                caps=True,
            ),
            x=x,
            # The label stands on the frame's own foot, wherever the writer drew it.
            y=y + frame_h - 16,
        ),
    ]
