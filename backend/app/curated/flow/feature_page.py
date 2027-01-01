"""A desk's first page as a feature presentation (D154): a full-bleed still and a film title.

The strongest video of the night is the page: its still across the measure, its title cut as a
film title in the condensed face, its running time as a screen's on-screen display, its channel
as `CH 03 · NAME`, and the rest of the tape as a strip of frames that runs off the page edge.
Nothing here names a desk or a source: a desk row states a `FeatureSpec`
(`contracts/desk_records.py`), and the same procedure prints a moodboard's key plate later.

The strongest frame is chosen by picture strength and rank, weighted by the desk row."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import JsonScalar, Reason
from app.curated.contracts.desk_records import FeatureSpec
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_crop_rules import subject_trust
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_provenance import source_digest
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.title_key import display_title, title_key
from app.curated.typeset import Cut
from app.curated.typeset.lines import balance_lines, break_lines

from .column_items import src_key
from .film_words import fact_line_short
from .form_primitives import _text, line_px_for
from .furniture.head import folio_band, inset
from .screen_picture import at as screen_at
from .stills import still_of, survives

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


def _fitted_lines(
    text: str, width: int, size: int, cut: str, *, limit: int, balance: bool = False
) -> list:
    """A display title's lines, each with its TRUE drawn width, at most `limit` of them.

    `form_primitives._lines` clamps a line's recorded width to the measure, so a fit loop that
    reads it can never see an overflow — the 1 Dec title clipped at the right edge with a green
    test. This measures with the same metrics the reader draws and keeps the width honest; the
    falsifier reads the same function.
    """

    from .form_primitives import _cut

    rows = (
        balance_lines(text, _cut(cut), size, width)
        if balance
        else break_lines(text, _cut(cut), size, width)
    )
    if len(rows) > limit:
        rows = rows[:limit]
    return [TextLine(text=row.text, width_px=round(row.width_px)) for row in rows]


def feature_page(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    frame: Frame,
    spec: FeatureSpec,
    cuts: Mapping[str, Cut],
    desk_id: str = "",
    tape: bool = True,
    avoid_keys: frozenset[str] = frozenset(),
) -> Feature:
    """The desk's page: the strongest frame full bleed, its title, and the tape as a strip."""
    items = [facts[one] for one in ids if one in facts and facts[one].picture is not None]
    if not items:
        return Feature()
    safe = [
        one
        for one in items
        if not (
            one.picture is not None
            and bool(one.picture.url)
            and src_key(one.picture.url) in avoid_keys
        )
    ]
    pool = safe or items
    drawable_picture = bool(safe)
    # The bleed ask: a still that survives four-edge bleed, and never a title card, a logo or a
    # picture whose words are its subject (art-direction §5: a title card is framed as an object).
    bleedable = [one for one in pool if drawable_picture and _earns_bleed(one)]
    refused = [one for one in pool if one not in bleedable]
    chosen, fields = strongest(bleedable or pool)
    type_led = not bleedable or not drawable_picture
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
    # The tape strip takes the page's foot, and it takes exactly the height its own frames need:
    # the row's share is its ceiling, the frames are its floor. A strip that reserves a fixed
    # share of the page and prints a 70 px row inside it leaves the page's foot empty — measured
    # on 1 Dec, 167 px of dark under the tape.
    rests = [one for one in safe if one.item_id != chosen.item_id]
    floor = spec.strip_floor_px.get(frame.frame_id, 120)
    frames = min(len(rests), max(1, width // (floor + 6)))
    frame_w = (width - (frames - 1) * 6) // frames if frames else width
    tallest = 0
    for one in rests[:frames]:
        if one.picture is None:
            continue
        px = of(one.picture).capacity
        aspect_h = px.px_h or 9
        aspect_w = px.px_w or 16
        tallest = max(tallest, round(frame_w * aspect_h / aspect_w))
    strip_h = min(int(height * spec.strip_share), tallest + 26) if frames else 0
    strip_h = max(strip_h, 0 if not frames else spec.strip_floor_px.get(frame.frame_id, 120) // 2)
    strip_top = frame.height_px - frame.margin_bottom_px - strip_h
    # The film title's face is a token row the desk names (`FeatureSpec.title_type`), so a
    # second desk sets its own display and no page procedure names a font.
    title_cut = _cut_of(style, spec.title_type, fallback="feature-title")
    osd_cut = _cut_of(style, spec.osd_type, fallback="label")
    meta_cut = _cut_of(style, spec.meta_type, fallback="label")
    usable = max(1, int(width * spec.title_fit_share))
    title_text = display_title(chosen.title or "")
    wanted = " ".join(title_text.split())
    floor = spec.title_floor_px
    deck_text = " ".join((chosen.deck or chosen.brief or "").split())
    if deck_text and title_key(deck_text) == title_key(chosen.title):
        deck_text = ""
    deck_lines: list[TextLine] = []
    deck_size = 0
    deck_cut = ""
    deck_line_px = 0
    if deck_text:
        type_row = style.types.get("meta") or style.types["body"]
        deck_spec = frame.type_scale.spec("meta", type_row)
        deck_size = round(deck_spec.size_px or getattr(type_row, "size_px", 14) or 14)
        deck_line_px = round(line_px_for("deck", deck_size))
        deck_cut = deck_spec.cut or getattr(type_row, "cut", "")
        deck_lines = _fitted_lines(deck_text, width, deck_size, deck_cut, limit=99, balance=True)
        if not deck_lines:
            deck_text = ""
    deck_h = deck_line_px * len(deck_lines) if deck_lines else 0
    deck_space = deck_h + 8 if deck_lines else 0

    def band_of(size: int, count: int) -> int:
        return (
            KICKER_PX
            + 10
            + round(line_px_for("title", size)) * max(1, count)
            + 8
            + deck_space
            + OSD_PX
            + 20
        )

    def fit_title(room: int | None, *, below_floor: bool = False) -> tuple[int, list, bool]:
        """The largest title that holds its whole phrase and, when asked, a band of room."""
        size = TITLE_CEIL_PX
        low = 24 if below_floor else max(24, min(floor, TITLE_FLOOR_PX))
        while size >= low:
            lines = _fitted_lines(
                title_text, usable, size, title_cut, limit=spec.title_max_lines, balance=True
            )
            if (
                lines
                and all(one.width_px <= usable for one in lines)
                and " ".join(one.text for one in lines) == wanted
                and (room is None or band_of(size, len(lines)) <= room)
            ):
                return size, lines, True
            size -= 2
        if room is not None and not below_floor:
            return fit_title(room, below_floor=True)
        line_cap = spec.title_max_lines + 3
        for candidate in range(low, 23, -2):
            rows = _fitted_lines(
                title_text, usable, candidate, title_cut, limit=line_cap, balance=True
            )
            if (
                rows
                and all(one.width_px <= usable for one in rows)
                and " ".join(one.text for one in rows) == wanted
                and len(rows) <= line_cap
                and not any(len(one.text.split()) == 1 for one in rows)
            ):
                return candidate, rows, False
        return (
            low,
            _fitted_lines(title_text, usable, low, title_cut, limit=line_cap, balance=True),
            False,
        )

    # **The cinema card** (`FeatureSpec.card_trim_bleed`): a type-led page whose still has to be
    # framed whole may still take the sheet's width. The card runs trim to trim at its own shape,
    # the page's room is spent on it first, and the title takes what is left down to its floor.
    # When the title cannot hold even there, the page keeps the card it always printed.
    # The floor fit every page takes unless the card's room earns a tighter band.
    # Computed first so `size` and `lines` are always set for the band below.
    size, lines, _fitted = fit_title(None)
    trim_card = 0
    if type_led and spec.card_trim_bleed and drawable_picture:
        card_h = round(frame.width_px * native_h / native)
        room_left = strip_top - card_h - 12
        card_size, card_lines, card_ok = fit_title(room_left)
        card_holds = (
            card_ok
            and band_of(card_size, len(card_lines)) <= room_left
            and " ".join(one.text for one in card_lines) == wanted
        )
        if card_holds:
            trim_card = card_h
            size, lines = card_size, card_lines
        else:
            reasons.append(
                Reason(
                    kind="layout",
                    code="feature.card_bleed_refused",
                    params={"card_h_px": card_h, "room_px": room_left, "floor_px": floor},
                )
            )
    title_h = round(line_px_for("title", size)) * max(1, len(lines))
    band_h = band_of(size, len(lines))
    band_top = strip_top - band_h
    density = spec.density or _house_density(style)
    share = round(width * spec.card_max_share)
    no_tape = not tape
    folio_top = min(
        frame.height_px - folio_band(style, frame), inset(style, frame, "body").bottom_px
    )

    def refit(room: int) -> None:
        nonlocal size, lines, title_h, band_h, deck_text, deck_lines, deck_h, deck_space
        if band_of(size, len(lines)) <= room:
            return
        new_size, new_lines, ok = fit_title(room)
        if not ok or band_of(new_size, len(new_lines)) > room:
            if deck_lines:
                deck_text = ""
                deck_lines = []
                deck_h = 0
                deck_space = 0
                new_size, new_lines, ok = fit_title(room)
            if not ok or band_of(new_size, len(new_lines)) > room:
                new_size, new_lines, _ = fit_title(room, below_floor=True)
        size, lines = new_size, new_lines
        title_h = round(line_px_for("title", size)) * max(1, len(lines))
        band_h = band_of(size, len(lines))

    screen = None
    for _ in range(4):
        title_h = round(line_px_for("title", size)) * max(1, len(lines))
        band_h = band_of(size, len(lines))
        band_top = strip_top - band_h
        if drawable_picture:
            if trim_card:
                cell = (0, 0, frame.width_px, trim_card)
            elif type_led:
                room_h = max(80, band_top - box_top - 24)
                wide = max(80, min(share, round(room_h * native / native_h)))
                tall = max(1, round(wide * native_h / native))
                cell = (
                    box_left + (width - wide) // 2,
                    box_top + max(0, (room_h - tall) // 2),
                    wide,
                    tall,
                )
            else:
                cell = (0, 0, width, max(int(height * 0.62), round(width * native_h / native)))
            screen = screen_at(style, chosen, cell, density=density)
            if screen is None:
                return Feature(reasons=reasons)
        if not no_tape:
            break
        picture_bottom = screen.y + screen.h if screen is not None else box_top
        room = max(0, folio_top - picture_bottom - 16)
        before = (size, tuple(one.text for one in lines), len(deck_lines))
        refit(room)
        after = (size, tuple(one.text for one in lines), len(deck_lines))
        if before == after:
            break

    reasons.append(
        Reason(
            kind="layout",
            code="feature.title_fit",
            params={"size": size, "lines": len(lines), "chars": len(title_text)},
        )
    )
    outer_h = band_h
    content_shift = 0
    if screen is not None:
        reasons.extend(screen.reasons)
        still_x, still_y, still_w, still_h = screen.x, screen.y, screen.w, screen.h
        drawn = screen.scale.native_px or (native, native_h)
        reasons.append(
            Reason(
                kind="layout",
                code="feature.card_fit",
                params={
                    "px": still_w,
                    "bleed": not type_led,
                    "rendition": drawn[0],
                    "density": density,
                    "share": share,
                    "native_px": native,
                    "native_h_px": native_h,
                    "file": screen.src.rsplit("/", 1)[-1],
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
                src=screen.src,
                credit=picture.credit,
                picture_digest=source_digest(screen.src, picture),
                alt=picture.label or title_text,
                picture_item_id=chosen.item_id,
                item_id=chosen.item_id,
                group_id=f"feature:{chosen.item_id}",
                picture_scale=screen.scale,
                picture_focal=screen.focal,
            )
        )
    if no_tape:
        picture_bottom = (screen.y + screen.h) if screen is not None else box_top
        room = max(0, folio_top - picture_bottom - 16)
        outer_h = max(band_h, room)
        band_top = picture_bottom + 8
        content_shift = max(0, (outer_h - band_h) // 2)
    out.append(
        Primitive(
            type="rule",
            role="rule",
            x_px=0,
            y_px=band_top,
            w_px=frame.width_px,
            h_px=outer_h if no_tape else band_h + 8,
            tone="stock",
        )
    )
    base = band_top + content_shift
    cursor = base + 10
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
            # The title card's title is how a reader opens the film: it states the item a
            # press opens, and claims no print (`open_item_id`, not `item_id`).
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
            ).model_copy(
                update={
                    "open_item_id": chosen.item_id,
                    "group_id": f"feature:{chosen.item_id}",
                }
            ),
            x=box_left,
            y=cursor,
        )
    )
    if deck_lines:
        out.append(
            _place(
                _text(
                    "deck",
                    deck_text,
                    x=0,
                    y=0,
                    w=width,
                    h=deck_line_px * len(deck_lines),
                    size=deck_size,
                    cut=deck_cut,
                    lines=list(deck_lines),
                    tone="chalk",
                ),
                x=box_left,
                y=base + 18 + KICKER_PX + title_h + 4,
            )
        )
    cursor = base + band_h - OSD_PX - 12
    # The on-screen display and the channel: in the band, under the title, never over the art.
    # The on-screen display's box is its own word's width: a display that claimed the whole
    # measure printed over the channel line beside it (the critic's `overlap` row, 2 per page).
    clock = fact_line_short(chosen)
    clock_lines = (
        _fitted_lines(clock, width, OSD_PX, osd_cut, limit=1, balance=True) if clock else []
    )
    clock_w = max(1, clock_lines[0].width_px + 4) if clock_lines else 0
    if clock_lines:
        out.append(
            _place(
                _text(
                    "label",
                    clock,
                    x=0,
                    y=0,
                    w=clock_w,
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
                w=max(1, width - clock_w - OSD_PX * 2),
                h=KICKER_PX + 3,
                size=KICKER_PX,
                cut=meta_cut,
                tone="accent",
                caps=True,
                tracking=2.0,
            ),
            x=box_left + clock_w + OSD_PX * 2,
            y=cursor + 8,
        )
    )
    # The tape: one strip at the page's foot, its frames fitted to the measure, each label on
    # its own frame's foot inside the measure.
    if frames and tape:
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
            credit=picture.credit,
            picture_digest=source_digest(picture.url, picture),
            alt=picture.label or item.title,
            picture_item_id=item.item_id,
            item_id=item.item_id,
            group_id=f"tape:{item.item_id}",
        ),
        _place(
            _text(
                "label",
                fact_line_short(item),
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
