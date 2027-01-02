"""A wall of screens sized by one fact (D154): the backbone, drawn once.

The owner's idea: YouTube is not reading, it is the glow of screens in a dark room. The desk's
second page is a video wall where **each screen's size is one fact** — a video's running time
today, a moodboard's colour share tomorrow — edge to edge inside a stated box, with thin
mullions. One procedure draws every such wall; what sizes a screen, how narrow a screen may
print, and what furniture a cell carries are the desk row's (`contracts/wall_spec.py
::WallSpec`), never a branch here.

The four laws the wall keeps, each stated on the plan:

- **A floor.** A screen narrower than the spec's floor for this frame never prints; its item
  leaves the wall and prints in a short-clips strip under it, with `wall.below_floor`.
- **Its own pixels.** A screen draws no wider than its still's own pixels (`max_factor`): the
  treemap takes the file as a max-size constraint, and a screen the file cannot fill is
  narrowed and centred inside its cell (`wall.pixel_cap`), never enlarged.
- **Legible furniture.** A lower-third that cannot set its title at the body floor drops to
  the title alone, then to the timecode alone (`wall.caption_fit`), never to smaller type.
- **A picture's lettering is not cut.** A still whose facts say its words matter prints whole
  inside its cell (`flow/pick_and_crop.py::whole_fit`), the cell's ground taking the rest.

The treemap is the squarified algorithm (Bruls, Huizing & van Wijk, 2000): rows of decreasing
weight, each laid left to right and aspect-corrected. It is deterministic, so two frames of one
night never disagree about a screen's place.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.curated.contracts.common import Reason
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.page_plan import Primitive
from app.curated.contracts.style import Frame, Style
from app.curated.contracts.wall_spec import WallSpec

from .contact_sheet import _board
from .form_primitives import _lines
from .screen_furniture import CHANNEL_PX, cut_of, furniture, size_of
from .stills import envelope_aspect, still_of, survives, weight_of
from .wall_ceiling import ceiling as _ceiling
from .wall_fit import (
    _balanced_title,
    _measured_caption_height,
    _picture,
    _strip,
    _strip_min_height,
)
from .wall_fit import (
    _content_aspect as _content_aspect,
)
from .wall_head import HAIRLINE_GAP_PX, _head


@dataclass(frozen=True)
class Wall:
    """What one wall measured and drew: its screens, the clips that left it, and its reasons."""

    primitives: list[Primitive]
    placed: list[str] = field(default_factory=list)
    short: list[str] = field(default_factory=list)
    reasons: list[Reason] = field(default_factory=list)
    height_px: int = 0


def _normalise(weights: Sequence[float]) -> list[float]:
    return [max(0.0, one) for one in weights]


def _fits(style: Style, words: str, width: int, size: int) -> bool:
    """Whether one line of these words prints inside this width at this size.

    A band's frame can be narrower than the channel it names: measured on 1 Dec's phone page,
    three 40 px frames carried three 80 px channel words and they printed over each other. The
    frame then keeps its picture and its timecode and names no channel — a word that does not fit
    its own frame is not printed (art-direction §5: nothing impossibly small, nothing over what it
    labels).
    """
    cut = cut_of(style, "screen-meta", fallback="label")
    rows = _lines(words, max(1, width), max(1, size), cut, 0.0, limit=1)
    return bool(rows) and rows[0].text.strip() == " ".join(words.split())


def channel_numbers(items: Sequence[ItemFacts]) -> dict[str, int]:
    """Each channel's number on this desk's dial: its own place in the order the desk prints.

    A broadcast screen states `CH 03 · NAME`, so the number is the channel's, never a constant
    in a page procedure: the first channel the desk shows is `01`, the next `02`. The feature
    page and the wall read this one function, so page one and page two never disagree about
    which channel is which.
    """
    numbers: dict[str, int] = {}
    for item in items:
        name = (getattr(item.creator, "name", "") or item.outlet or "").upper()
        if name and name not in numbers:
            numbers[name] = len(numbers) + 1
    return numbers


def _mullioned(cell: tuple[int, int, int, int], mullion: int) -> tuple[int, int, int, int]:
    """A screen inside its cell, the mullion's dark taken off its edges: the wall's hairlines."""
    if mullion <= 0:
        return cell
    gap = max(1, mullion)
    x, y, width, height = cell
    return (x + gap // 2, y + gap // 2, max(1, width - gap), max(1, height - gap))


def wall(
    style: Style,
    facts: Mapping[str, ItemFacts],
    ids: Sequence[str],
    *,
    box: tuple[int, int, int, int],
    spec: WallSpec,
    frame: Frame,
    cuts: Mapping[str, object] | None = None,
    desk_id: str = "",
    share: tuple[int, int] = (1, 1),
) -> Wall:
    """The wall: every item that earns a screen, sized by the spec's weight fact.

    `share` is the wall's own place in the desk's pages — `(how many, which one)` — so a wall
    that runs over two pages states the page it is on in its running head. `cuts` is the plane's
    type cuts, kept in the signature for the desk that hands them over and read by no screen: a
    cell's words take their faces from the row's type names (`WallSpec.title_type`), so a screen
    never sets type from a cut it did not ask for.
    """
    screen_floor = spec.floor_px.get(frame.frame_id, min(spec.floor_px.values(), default=120))
    items = [facts[one] for one in ids if one in facts and facts[one].picture is not None]
    reasons: list[Reason] = []
    if not items:
        return Wall(primitives=[], reasons=reasons)
    channels = channel_numbers(items)
    # The head's room is taken before the layout (it never moves), and its words are filled in
    # after it: the count is the screens the sheet really seats, not the tape it was handed.
    _, head_px = _head(
        style, frame, box, spec=spec, screens=len(items), minutes=0.0, share=share, reason=[]
    )
    box = (box[0], box[1] + head_px, box[2], max(1, box[3] - head_px))
    weights = _normalise([weight_of(one, spec.weight) or 1.0 for one in items])
    # The material's shape comes first: each frame is as wide as its own picture's envelope at
    # the row's height, so the wall never crops a screen to fill a cell it does not fit and no
    # cell holds the air a smaller picture left (ADR-0121: the layout changes to the material).
    stills = [still_of(item, margin=spec.envelope_margin) for item in items]
    untrusted = [one for one in stills if one is not None and not one.trusted]
    if untrusted:
        # The crop law does not trust the subject of these stills, so the wall crops them from
        # the centre and says once how many, never a reason per picture.
        reasons.append(
            Reason(
                kind="layout",
                code="crop.subject_untrusted",
                params={"count": len(untrusted), "crop": "centre"},
            )
        )
    aspects = [envelope_aspect(still) if still is not None else 16 / 9 for still in stills]
    caps = [_ceiling(spec, one) for one in items]
    foot_px = size_of(style, spec.meta_type, fallback="row-meta") or CHANNEL_PX
    # The band is where a screen prints when no row can hold it, so half the row's floor is its own
    # floor: enough height for a picture and its channel word, never a 20 px sliver.
    band_floor = round(screen_floor / 2 / max(1e-6, max(aspects))) + foot_px + 2
    frame_caption_max = spec.caption_px_by_frame.get(frame.frame_id)
    portrait_floor = spec.portrait_floor_px.get(frame.frame_id, 0)
    measured = frame_caption_max is not None or portrait_floor > 0

    def caption_height_for(item: ItemFacts, cell: tuple[int, int, int, int]) -> int:
        if measured and frame_caption_max is not None:
            return _measured_caption_height(style, item, cell[2], spec, frame_caption_max)
        return spec.caption_px

    if measured:

        def board_caption_for(index: int, column_w: int) -> int:
            if frame_caption_max is None:
                return spec.caption_px
            return _measured_caption_height(style, items[index], column_w, spec, frame_caption_max)

        landscape = [
            index for index in range(len(items)) if not (portrait_floor > 0 and aspects[index] < 1)
        ]
        band_portraits = len(landscape) < len(items)

        def legacy_for(indices: list[int]):
            return _board(
                [aspects[index] for index in indices],
                [caps[index] for index in indices],
                [weights[index] for index in indices],
                box,
                least_px=screen_floor,
                caption_px=spec.caption_px,
                size_floor=spec.size_floor,
                row_floor_share=spec.row_floor_share,
                gap_px=spec.mullion_px,
                band_floor_px=band_floor,
            )

        def row_summary(indices: list[int], legacy_frames: list[tuple[int, int, int, int] | None]):
            rows: dict[int, list[int]] = {}
            for local, frame_box in enumerate(legacy_frames):
                if frame_box is not None:
                    rows.setdefault(frame_box[1], []).append(local)
            heights: set[int] = set()
            full_ok = True
            full_rows = 0
            for _y, locals_in_row in sorted(rows.items()):
                wanted = box[2] / max(
                    1e-6,
                    sum(aspects[indices[local]] for local in locals_in_row),
                )
                expected = max(
                    1,
                    round(
                        min(
                            wanted,
                            min(caps[indices[local]] for local in locals_in_row),
                        )
                    ),
                )
                actual = 0
                for local in locals_in_row:
                    frame = legacy_frames[local]
                    if frame is not None:
                        actual = max(actual, frame[3])
                if actual < expected - 1:
                    full_ok = False
                else:
                    full_rows += 1
                heights.add(actual)
            return rows, heights, full_ok, full_rows

        board_indices = list(landscape)
        if band_portraits:
            pre_frames, _pre_used, _pre_band = legacy_for(landscape)
            _rows, heights, full_ok, _full_rows = row_summary(landscape, pre_frames)
            if full_ok and len(heights) == 1 and _rows:
                seated_local = [local for local, one in enumerate(pre_frames) if one is not None]
                rest_local = [local for local, one in enumerate(pre_frames) if one is None]
                ordered_local = sorted(
                    seated_local,
                    key=lambda local: (
                        -weights[landscape[local]],
                        -len(items[landscape[local]].title or ""),
                        landscape[local],
                    ),
                )
                board_indices = [landscape[local] for local in [*ordered_local, *rest_local]]
        board_aspects = [aspects[index] for index in board_indices]
        board_caps = [caps[index] for index in board_indices]
        board_weights = [weights[index] for index in board_indices]

        def board_caption(local: int, column_w: int) -> int:
            return board_caption_for(board_indices[local], column_w)

        def run_board(height_px: int, row_cap: int | None, scale: bool):
            sub_box = (box[0], box[1], box[2], max(1, height_px))
            sub_frames, sub_used, sub_band = _board(
                board_aspects,
                board_caps,
                board_weights,
                sub_box,
                least_px=screen_floor,
                caption_px=spec.caption_px,
                size_floor=spec.size_floor,
                row_floor_share=spec.row_floor_share,
                gap_px=spec.mullion_px,
                band_floor_px=band_floor,
                portrait_floor_px=portrait_floor,
                caption_for=board_caption,
                row_cap=row_cap,
                scale_to_fit=scale,
            )
            full_frames: list[tuple[int, int, int, int] | None] = [None for _one in items]
            for local, item_index in enumerate(board_indices):
                full_frames[item_index] = sub_frames[local]
            return full_frames, sub_used, sub_band

        legacy_frames, _legacy_used, _legacy_band = legacy_for(board_indices)
        _legacy_rows, _legacy_heights, _legacy_ok, full_rows = row_summary(
            board_indices, legacy_frames
        )
        row_cap = full_rows
        frames, used, band_h = run_board(box[3], row_cap or None, False)
        strip_now = [items[index] for index, one in enumerate(frames) if one is None]
        if strip_now and row_cap:
            strip_min = _strip_min_height(
                style,
                strip_now,
                foot_px=foot_px,
                channels=channels,
                width=box[2],
                spec=spec,
                portrait_floor_px=portrait_floor,
            )
            if strip_min is not None and used + HAIRLINE_GAP_PX + strip_min > box[3]:
                shorter = max(1, box[3] - strip_min - HAIRLINE_GAP_PX)
                trial, trial_used, trial_band = run_board(shorter, row_cap, True)
                if any(one is not None for one in trial):
                    frames, used, band_h = trial, trial_used, trial_band
    else:
        frames, used, band_h = _board(
            aspects,
            caps,
            weights,
            box,
            least_px=screen_floor,
            caption_px=spec.caption_px,
            size_floor=spec.size_floor,
            row_floor_share=spec.row_floor_share,
            gap_px=spec.mullion_px,
            band_floor_px=band_floor,
        )
        seated_bottom = max(
            (one[1] + one[3] for one in frames if one is not None),
            default=box[1] - spec.caption_px,
        )
        room = box[1] + box[3] - (seated_bottom + spec.caption_px + HAIRLINE_GAP_PX)
        if any(one is None for one in frames) and room < band_floor:
            # The band needs a screen's own floor to be a band and not three stamps (1 Dec
            # phone: 40 px frames under 80 px words). The sheet yields a row so the tape can
            # print: the page never reports success with a band nobody can read.
            shorter = (box[0], box[1], box[2], max(1, box[3] - band_floor))
            frames, used, band_h = _board(
                aspects,
                caps,
                weights,
                shorter,
                least_px=screen_floor,
                caption_px=spec.caption_px,
                size_floor=spec.size_floor,
                row_floor_share=spec.row_floor_share,
                gap_px=spec.mullion_px,
                band_floor_px=band_floor,
            )
        unseated = [aspects[index] for index, one in enumerate(frames) if one is None]
        if unseated and any(aspect < 1 for aspect in unseated):
            # why: a portrait strip screen needs room for its frame and label · ADR-0121
            reserve = min(
                max(round(screen_floor), spec.strip_px) + foot_px + 36,
                max(0, box[3] - screen_floor),
            )
            if reserve > 0:
                shorter = (box[0], box[1], box[2], max(1, box[3] - reserve))
                trial, trial_used, trial_band = _board(
                    aspects,
                    caps,
                    weights,
                    shorter,
                    least_px=screen_floor,
                    caption_px=spec.caption_px,
                    size_floor=spec.size_floor,
                    row_floor_share=spec.row_floor_share,
                    gap_px=spec.mullion_px,
                    band_floor_px=band_floor,
                )
                if sum(1 for one in trial if one is not None) >= sum(
                    1 for one in frames if one is not None
                ):
                    frames, used, band_h = trial, trial_used, trial_band
    # Keep the head and sheet at the offered top; unfilled room belongs below the sheet.
    # The negotiation: a frame is one screen, and a picture takes the largest frame its crop
    # envelope survives. A picture no frame can hold prints whole on that frame's mat
    # (`crop.fit_whole`), never a crop that cuts a face or a word.
    assignment: dict[int, int] = {}
    moved = 0
    if measured:
        assignment = {index: index for index, one in enumerate(frames) if one is not None}
    else:
        seated = [(index, one) for index, one in enumerate(frames) if one is not None]
        seated.sort(key=lambda pair: -(pair[1][2] * pair[1][3]))
        order = [index for index, _one in seated]
        taken: set[int] = set()
        for index, still in enumerate(stills):
            if frames[index] is None:
                continue
            for cell_index in order:
                if cell_index in taken:
                    continue
                cell = frames[cell_index]
                if cell is None:
                    continue
                if still is None or survives(cell, still, spec.envelope_tolerance):
                    assignment[index] = cell_index
                    taken.add(cell_index)
                    if cell_index != index:
                        moved += 1
                    break
    if moved:
        reasons.append(Reason(kind="layout", code="wall.reassigned", params={"pictures": moved}))
    placed: list[str] = []
    short: list[str] = []
    primitives: list[Primitive] = []
    strip_items: list[ItemFacts] = []
    grid_bottom = box[1]
    for index, item in enumerate(items):
        cell = frames[assignment.get(index, -1)] if index in assignment else frames[index]
        if cell is None:
            strip_items.append(item)
            continue
        if index not in assignment:
            reasons.append(
                Reason(
                    kind="layout",
                    code="crop.fit_whole",
                    params={"item": item.item_id},
                )
            )
        if cell[2] < screen_floor or cell[3] < 1:
            # A screen the sheet could only give less than the row's floor is not dropped from the
            # page: it prints in the band at the foot, which is what the band is for (`strip_px`:
            # "so a clip under the floor still prints on the page").
            short.append(item.item_id)
            strip_items.append(item)
            continue
        placed.append(item.item_id)
        caption_h = caption_height_for(item, cell)
        screen = _mullioned(cell, spec.mullion_px)
        if measured:
            natural_w = max(1, round(screen[3] * aspects[index]))
            if natural_w < screen[2] - max(4, spec.mullion_px * 2):
                offset = (screen[2] - natural_w) // 2
                screen = (screen[0] + offset, screen[1], natural_w, screen[3])
        caption = (cell[0], cell[1] + cell[3], cell[2], caption_h)
        grid_bottom = max(grid_bottom, cell[1] + cell[3] + caption_h)
        primitives.extend(_picture(style, item, screen, spec=spec, reason=reasons))
        cells = furniture(
            style,
            item,
            screen,
            caption,
            spec=spec,
            channel=channels.get(
                (getattr(item.creator, "name", "") or item.outlet or "").upper(), 1
            ),
            reason=reasons,
        )
        if measured and frame_caption_max is not None:
            cells = [_balanced_title(style, item, one, caption[2], spec) for one in cells]
        primitives.extend(cells)
    # The screens the sheet had no room for keep their place on the tape: they print as a
    # short-clips strip under it, at the strip's own floor, so no clip of the night vanishes.
    # The band at the foot prints the screens a full row could not hold, at the height the sheet
    # and the band chose together (`_board`), so the page fills its measure and no screen is
    # stretched across the width to meet a margin. Its top is measured from the lowest frame the
    # sheet seated, not from the sheet's own height: a band placed on a summed height overlapped
    # the last row's pictures and captions on the 1 Dec wall (found on the size_floor 0.25 shot).
    if measured:
        strip_top = (grid_bottom + HAIRLINE_GAP_PX) if placed else grid_bottom
    else:
        seated_bottom = max(
            (one[1] + one[3] for one in frames if one is not None),
            default=box[1] - spec.caption_px,
        )
        strip_top = seated_bottom + spec.caption_px + HAIRLINE_GAP_PX
    # The band's height is the one the sheet chose, its stated floor, and never more room than the
    # page has left: a band the page cannot hold is no band (`wall.overflow` states the screens).
    left_room = max(0, box[1] + box[3] - strip_top)
    strip_room = left_room if strip_items else max(0, min(max(spec.strip_px, band_h), left_room))
    band, band_shown, band_minutes = _strip(
        style,
        strip_items,
        foot_px=foot_px,
        channels=channels,
        box=box,
        top=strip_top,
        height_px=strip_room,
        spec=spec,
        reason=reasons,
        portrait_floor_px=portrait_floor,
    )
    primitives.extend(band)
    # The page is full when the sheet and the band under it fill the room between them: the air a
    # wall still leaves is stated, never hidden (`wall.air`).
    filled = used + (HAIRLINE_GAP_PX + strip_room if band else 0)
    if filled and box[3] - filled > filled * 0.05:
        reasons.append(
            Reason(
                kind="layout",
                code="wall.air",
                params={"px": int(box[3] - filled), "screens": len(placed)},
            )
        )
    if band_shown < len(strip_items):
        # A screen the page could not seat, even in its band: the page says so, names the row that
        # could hold it (a second page is `WallSpec.pages`), and the colophon prints the count. A
        # screen is never dropped without a reason the reader can read.
        reasons.append(
            Reason(
                kind="layout",
                code="wall.overflow",
                params={
                    "shown": band_shown,
                    "unshown": len(strip_items) - band_shown,
                    "pages": spec.pages,
                    "band_px": strip_room,
                    "floor_px": screen_floor,
                },
            )
        )
    if short:
        reasons.append(
            Reason(
                kind="layout",
                code="wall.below_floor",
                params={"count": len(short), "floor_px": screen_floor},
            )
        )
    reasons.append(
        Reason(
            kind="layout",
            code="wall.band",
            params={
                "screens": len(placed),
                "short": len(short),
                "floor_px": screen_floor,
                "weight": spec.weight,
            },
        )
    )
    head, _room = _head(
        style,
        frame,
        (box[0], box[1] - head_px, box[2], box[3]),
        spec=spec,
        screens=len(placed) + band_shown,
        minutes=sum(weight_of(facts[one], spec.weight) for one in placed) + band_minutes,
        share=share,
        reason=reasons,
    )
    bottom = max((one.y_px + one.h_px for one in [*head, *primitives]), default=box[1])
    spare = max(0, box[1] + box[3] - bottom)
    if spare >= 16 and primitives:
        head_bottom = max((one.y_px + one.h_px for one in head), default=box[1])
        content_top = min(one.y_px for one in primitives)
        shift = spare // 2
        if content_top - head_bottom + shift <= 0.10 * frame.height_px:
            primitives = [one.model_copy(update={"y_px": one.y_px + shift}) for one in primitives]
    return Wall(
        primitives=[*head, *primitives],
        placed=placed,
        short=short,
        reasons=reasons,
        height_px=box[3],
    )
