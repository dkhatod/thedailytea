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

from app.curated.contracts.common import Reason
from app.curated.contracts.desk_records import FeatureSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_crop_rules import subject_trust
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Frame, Style
from app.curated.typeset import Cut

from .form_primitives import _text
from .wall import still_of, survives, weight_of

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
) -> tuple[ItemFacts, dict[str, object]]:
    """The frame that earns the page: measured sharpness and the desk's rank, weighted."""
    best = items[0]
    best_score = -1.0
    fields: dict[str, object] = {}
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
    capacity = of(picture).capacity
    native = capacity.px_w or width
    still_h = round(width * 9 / 16)
    still_w = min(width, native)
    focus_h = int(height * 0.62)
    out.append(
        Primitive(
            type="picture",
            role="picture",
            x_px=0 if not type_led else box_left + (width - still_w) // 2,
            y_px=0 if not type_led else box_top,
            w_px=frame.width_px if not type_led else still_w,
            h_px=focus_h if not type_led else still_h,
            src=picture.url,
            alt=picture.label or chosen.title,
            picture_item_id=chosen.item_id,
            item_id=chosen.item_id,
            group_id=f"feature:{chosen.item_id}",
        )
    )
    # The scrim: the film title stands on the picture's own dark, as a title card does, and it
    # is as deep as the title it carries — a band shorter than its own title cuts the last line.
    scrim_h = int(focus_h * 0.62)
    out.append(
        Primitive(
            type="rule",
            role="rule",
            x_px=0,
            y_px=box_top + focus_h - scrim_h,
            w_px=frame.width_px,
            h_px=scrim_h,
            tone="stock",
        )
    )
    kicker = _text(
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
    )
    title_cut = (
        style.types["archivo-narrow-600"].cut
        if "archivo-narrow-600" in style.types
        else style.types["feature-title"].cut
    )
    size = TITLE_CEIL_PX
    usable = max(1, int(width * spec.title_fit_share))
    lines: list = []
    while size > TITLE_FLOOR_PX:
        lines = _fitted_lines(chosen.title or "", usable, size, title_cut, limit=3)
        if lines and all(one.width_px <= usable for one in lines):
            break
        size -= 4
    title_h = int(size * 1.05) * max(1, len(lines))
    need = title_h + KICKER_PX + 30
    if need > scrim_h:
        scrim_h = min(int(focus_h * 0.92), need)
        out[1] = out[1].model_copy(update={"y_px": box_top + focus_h - scrim_h, "h_px": scrim_h})
    kicker_top = box_top + focus_h - scrim_h + 14
    out.append(
        _place(
            kicker,
            x=box_left,
            y=kicker_top,
        )
    )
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
            y=kicker_top + KICKER_PX + 10,
        )
    )
    # The on-screen display: the running time, and the channel, as a screen states them.
    minutes = weight_of(chosen, "facts.length")
    osd_cut = (
        style.types["archivo-narrow-400"].cut
        if "archivo-narrow-400" in style.types
        else style.types["label"].cut
    )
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
                align="right",
                caps=True,
                tracking=3.0,
            ),
            x=box_left,
            y=box_top + 12,
        )
    )
    name = (getattr(chosen.creator, "name", "") or chosen.outlet or "").upper()
    channel = spec.channel_word.format(number=3, name=name)
    out.append(
        _place(
            _text(
                "label",
                channel,
                x=0,
                y=0,
                w=width,
                h=KICKER_PX + 3,
                size=KICKER_PX,
                cut=style.types["label"].cut,
                tone="chalk",
                caps=True,
                tracking=2.0,
            ),
            x=box_left,
            y=box_top + 12,
        )
    )
    # The rest of the tape: one strip of frames, the last deliberately running off the page.
    rest = [one for one in items if one.item_id != chosen.item_id][: spec.strip_frames]
    strip_top = box_top + height - int(height * spec.strip_fraction)
    strip_h = int(height * spec.strip_fraction) - 12
    floor = spec.strip_floor_px.get(frame.frame_id, 120)
    fits = max(1, width // (floor + 6))
    rest = rest[:fits]
    frames = len(rest)
    if frames:
        frame_w = (width - (frames - 1) * 6) // frames
        for index, item in enumerate(rest):
            out.extend(
                _strip_frame(
                    style,
                    item,
                    x=box_left + index * (frame_w + 6),
                    y=strip_top,
                    w=frame_w,
                    h=strip_h,
                    weight=weight_of(item, "facts.length"),
                    cut=style.types["row-meta"].cut,
                )
            )
        reasons.append(
            Reason(
                kind="layout",
                code="feature.strip_overflows",
                params={
                    "frames": frames,
                    "px": max(0, box_left + frames * (frame_w + 6) - frame.width_px),
                },
            )
        )
    return Feature(primitives=out, chosen=chosen.item_id, reasons=reasons)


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
    drawn = min(w, native)
    return [
        Primitive(
            type="picture",
            role="picture",
            x_px=max(0, x),
            y_px=max(0, y),
            w_px=max(1, drawn),
            h_px=max(1, h),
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
            y=y + h - 16,
        ),
    ]
