"""Place the lead sky, poster, lockup and each full-width band."""

from __future__ import annotations

from app.curated.contracts.block_language import Primitive as StylePrimitive
from app.curated.contracts.facts import Entry
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import Primitive, TextLine
from app.curated.contracts.picture_facts import of
from app.curated.contracts.picture_scale import stated

from .composition_facts import floor_of, required_floor, token_for, values_for
from .composition_text import cut_and_lines, emit, text_part
from .composition_types import Scene
from .errors import FlowError
from .form_method import chord_of, ground_of
from .form_primitives import _lines, _picture, _text, _width


def sky_field(primitive: object, scene: Scene) -> list[Primitive]:
    """The lead's own sky: a sharp banner, or the show's colour field."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    entry = scene.rows[0]
    ground = ground_of(entry)
    if ground.picture is not None:
        part = _picture(
            entry,
            ground.picture,
            x=0,
            y=0,
            w=scene.frame.width_px,
            h=scene.height_px,
            role="ground",
            slot="lead",
            franchise="",
            group="sky",
            fit="cover",
            treatment="scrim",
        )
        return emit(primitive, scene, part, entry=entry)
    # A colour field is a plan rule, not a measured part: it has no cut or lines.
    from app.curated.contracts.page_plan import Primitive as PlanPrimitive

    plan = PlanPrimitive(
        type="rule",
        x_px=0,
        y_px=0,
        w_px=scene.frame.width_px,
        h_px=scene.height_px,
        role="ground",
        tone=primitive.tone or "stock",
        group_id="sky:colour_field",
    )
    for code in primitive.effects:
        if code == "field.from_palette":
            chord = chord_of(entry, scene.direction)
            plan = plan.model_copy(
                update={
                    "form": (plan.form or plan_form(scene)).model_copy(
                        update={
                            "night": chord.night,
                            "accent": chord.accent,
                            "ink": chord.ink,
                            "effects": tuple(primitive.effects),
                        }
                    )
                }
            )
    return [plan]


def plan_form(scene: Scene):
    """The one form record a composed part starts from."""

    return FormMarks(route_id=scene.direction.route_id, form=scene.direction.form)


def poster(primitive: object, scene: Scene) -> list[Primitive]:
    """The native poster rises into the masthead; no crop and no upscale.

    When the franchise states no cover anywhere, the band art is the hero at its
    own size. An address nobody measured cannot claim pixels, so it prints no
    stand-in; the ingest picture desk measures it before the next edition.
    """

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    entry = scene.rows[0]
    cover = entry.picture
    if cover is not None and of(cover).affordance.refusal is not None:
        cover = None
    picture = cover if cover is not None else entry.banner
    if picture is None or not picture.url:
        return []
    capacity = of(picture).capacity
    native_w = capacity.px_w
    native_h = capacity.px_h
    if native_w is None or native_h is None:
        return []
    narrow = scene.frame.width_px < 500
    limit = floor_of(scene.floors, "poster", narrow, 366 if narrow else 460)
    width = min(native_w, limit if cover is not None else scene.frame.width_px)
    height = round(width * native_h / native_w)
    part = _picture(
        entry,
        picture,
        x=floor_of(scene.floors, "poster_x", narrow, 12 if narrow else 20),
        y=0,
        w=width,
        h=height,
        role="picture",
        slot="lead",
        franchise="",
        group=f"franchise:{scene.franchise}",
    )
    return emit(primitive, scene, part, entry=entry)


def lead_lockup(primitive: object, scene: Scene) -> list[Primitive]:
    """The masthead, desk, title and meta stand on the sky in reading order."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    frame = scene.frame
    narrow = frame.width_px < 500
    floors = scene.floors
    token = token_for(scene.style, scene.route)
    display_cut = token.cuts["display"]
    text_cut = token.cuts["text"]
    display_tracking = token.display_tracking_px or 0.0
    masthead_tracking = token.masthead_tracking_px or 0.0
    mast_x = floor_of(floors, "masthead_x", narrow, 16 if narrow else 496)
    mast_y = floor_of(floors, "masthead_y", narrow, 10 if narrow else 18)
    mast_w = floor_of(floors, "masthead_w", narrow, 170 if narrow else 260)
    mast_size = floor_of(floors, "masthead", narrow, 23 if narrow else 34)
    desk_x = floor_of(floors, "desk_x", narrow, 196 if narrow else 496)
    desk_y = floor_of(floors, "desk_y", narrow, 13 if narrow else 60)
    desk_w = floor_of(floors, "desk_w", narrow, 178 if narrow else 260)
    desk_size = floor_of(floors, "desk_size", narrow, 8 if narrow else 9)
    title_x = floor_of(floors, "title_x", narrow, 196 if narrow else 496)
    # On a phone the cover owns the full width, so its title sits below the art,
    # never over it. A4 keeps the quiet side beside the plate.
    title_y = floor_of(floors, "title_y", narrow, 190)
    title_w = frame.width_px - title_x - (12 if not narrow else 16)
    cut = display_cut
    sizes = (int(floors.get("title_a4", 42)), int(floors.get("title_a4_second", 38)))
    if narrow:
        sizes = (int(floors.get("title_phone", 20)),)
    title_text = scene.values["entry.series"]
    title_text = str(title_text)
    sizes = cut_and_lines(title_text, title_w, sizes, cut)
    lines = _lines(title_text, title_w, sizes[-1], cut, display_tracking, limit=2)
    children = {one.style: one for one in primitive.children if one.style}
    group = f"franchise:{scene.franchise}:title"
    out: list[Primitive] = []
    if narrow:
        out.extend(
            text_part(
                scene,
                role="title",
                text=title_text,
                x=title_x,
                y=title_y,
                w=title_w,
                h=sizes[0] * len(lines) + 4,
                size=sizes[0],
                cut=cut,
                tracking=display_tracking,
                lines=lines,
                franchise=scene.franchise,
                group=group,
                slot="lead",
                primitive=children.get("band-title"),
            )
        )
    else:
        for index, line in enumerate(lines):
            size = sizes[0] if index == 0 else sizes[-1]
            out.extend(
                text_part(
                    scene,
                    role="title",
                    text=line.text,
                    x=title_x,
                    y=title_y + (0 if index == 0 else sizes[0] + floors["lead_title_step_gap_px"]),
                    w=min(
                        frame.width_px - title_x - 4,
                        _width(line.text, cut, size, display_tracking) + 4,
                    ),
                    h=size + scene.floors["label_height_pad_px"],
                    size=size,
                    cut=cut,
                    tracking=display_tracking,
                    franchise=scene.franchise if index == 0 else "",
                    group=group,
                    slot="lead",
                    lines=[TextLine(text=line.text, width_px=line.width_px)],
                    primitive=children.get("band-title"),
                )
            )
    title_h = sizes[0] * len(lines) + (4 if narrow else 6)
    meta_y = title_y + title_h + floors["lead_meta_gap_px"]
    meta_size = floors["lead_meta_size_phone" if narrow else "lead_meta_size"]
    out.extend(
        text_part(
            scene,
            role="label",
            text=str(scene.values["entry.batch"]),
            x=title_x,
            y=meta_y,
            w=title_w,
            h=15,
            size=meta_size,
            cut=text_cut,
            group=f"franchise:{scene.franchise}:meta",
            primitive=children.get("meta"),
        )
    )
    nested = scene.values["entry.nested"]
    if nested:
        out.extend(
            text_part(
                scene,
                role="label",
                text=str(nested),
                x=title_x,
                y=meta_y + floors["lead_meta_row_px"],
                w=title_w,
                h=15,
                size=meta_size,
                cut=text_cut,
                group=f"franchise:{scene.franchise}:nested",
                primitive=children.get("meta"),
            )
        )
    # The name prints last: r7 lays the figure over the paper's name, and the
    # name must still read on top of the picture.
    out.extend(
        text_part(
            scene,
            role="masthead",
            text=str(scene.values["label.paper.name"]),
            x=mast_x,
            y=mast_y,
            w=mast_w,
            h=mast_size + 5,
            size=mast_size,
            cut=token.cuts["numeral"],
            tracking=masthead_tracking,
            primitive=children.get("masthead"),
        )
    )
    out.extend(
        text_part(
            scene,
            role="label",
            text=str(scene.values["route.desk"]),
            x=desk_x,
            y=desk_y,
            w=desk_w,
            h=desk_size + 4,
            size=desk_size,
            cut=text_cut,
            tracking=(token.desk_tracking_phone_px if narrow else token.desk_tracking_px) or 0.0,
            caps=True,
            align="right" if narrow else "left",
            tone="paper",
            primitive=children.get("label"),
        )
    )
    return out


def _numeral(
    primitive: StylePrimitive,
    scene: Scene,
    *,
    entry: Entry,
    x: int,
    y: int,
    w: int,
    h: int,
    size: int,
    text: str,
    line_px: int,
    group: str,
    cross: bool | None = None,
) -> list[Primitive]:
    """One number as an image: cut from its show's art, at the one place both pages draw it.

    A numeral is a type role and an effect, not a primitive: the text stands on plan
    fields the reader already draws, and `cross`/`monumental` are the page's one spectacle
    (one per sheet, judged by `validate_form_marks`). `cross=None` leaves the mark as the
    form stamped it; a diptych states which half may cross.
    """
    token = token_for(scene.style, scene.route)
    picture = entry.banner or entry.picture
    part = _text(
        "numeral",
        text,
        x=x,
        y=y,
        w=w,
        h=h,
        size=size,
        cut=token.cuts["numeral"],
        slot="lead",
        franchise="",
        group=group,
        lines=[TextLine(text=text, width_px=line_px)] if text else [],
        src=picture.url if picture is not None else None,
        tracking=-size * (token.numeral_tracking_ratio or 0.0),
    )
    out = emit(primitive, scene, part, entry=entry)
    if cross is None:
        return out
    return [
        part_out.model_copy(
            update={
                "form": part_out.form.model_copy(update={"cross": cross, "monumental": cross})
                if part_out.form is not None
                else None
            }
        )
        for part_out in out
    ]


def numeral(primitive: object, scene: Scene) -> list[Primitive]:
    """One numeral, cut from the art, crossing the lead band's edge."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    entry = scene.rows[0]
    narrow = scene.frame.width_px < 500
    floors = scene.floors
    token = token_for(scene.style, scene.route)
    text = str(scene.values["entry.episode"])
    x = floor_of(floors, "numeral_x", narrow, 100 if narrow else 350)
    y = floor_of(floors, "numeral_y", narrow, 330 if narrow else 360)
    w = floor_of(floors, "numeral_w", narrow, 280 if narrow else 400)
    h = int(floors.get("phone_numeral" if narrow else "numeral", 275 if narrow else 326))
    size = int(
        floors.get("phone_numeral_size" if narrow else "numeral_size", 250 if narrow else 300)
    )
    return _numeral(
        primitive,
        scene,
        entry=entry,
        x=x,
        y=y,
        w=w,
        h=h,
        size=size,
        text=text,
        line_px=int(w * (token.numeral_width_share or 1.0)),
        group=f"franchise:{scene.franchise}:numeral",
    )


def band_field(primitive: object, scene: Scene) -> list[Primitive]:
    """A follower's own banner is its band: one field, at native art where needed."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    entry = scene.rows[0]
    banner = entry.banner
    x, y, w, h = 0, int(scene.y_px), scene.frame.width_px, max(8, int(scene.height_px))
    group = f"franchise:{scene.franchise}:field"
    if banner is not None and banner.url:
        part = _picture(
            entry,
            banner,
            x=x,
            y=y,
            w=w,
            h=h,
            role="ground",
            slot="follower",
            franchise="",
            group=group,
            fit="cover",
            treatment="scrim",
        )
        return emit(primitive, scene, part, entry=entry)
    from app.curated.contracts.page_plan import Primitive as PlanPrimitive

    plan = PlanPrimitive(
        type="picture",
        role="ground",
        x_px=x,
        y_px=y,
        w_px=w,
        h_px=h,
        slot="follower",
        picture_scale=stated((None, None), treatment="scrim"),
        group_id=group,
    )
    cover = entry.picture
    native_w = of(cover).capacity.px_w if cover is not None else None
    art: list[Primitive] = []
    if cover is not None and cover.url and native_w is not None:
        child = next((one for one in primitive.children if one.type == "picture"), primitive)
        part = _picture(
            entry,
            cover,
            x=0,
            y=y,
            w=min(w, native_w),
            h=h,
            role="ground",
            slot="follower",
            franchise="",
            group=f"{group}:art",
            fit="cover",
            treatment="plane_art",
        )
        art = emit(child, scene, part, entry=entry)
    return [plan, *art]


def band_lockup(primitive: object, scene: Scene) -> list[Primitive]:
    """The band's words stand inside its field, never on a separate plate."""

    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    frame = scene.frame
    narrow = frame.width_px < 500
    label_w = frame.width_px - 32 if narrow else floor_of(scene.floors, "band_label_w", narrow, 330)
    right = scene.right
    label_x = (
        frame.width_px - label_w - scene.floors["follower_label_right_gap_px"]
        if right
        else floor_of(scene.floors, "band_label_x", narrow, 16)
    )
    cursor = int(scene.y_px) + floor_of(scene.floors, "band_label_y", narrow, 12 if narrow else 14)
    token = token_for(scene.style, scene.route)
    cut = token.cuts["display"]
    display_tracking = token.display_tracking_px or 0.0
    text_cut = token.cuts["text"]
    size = (
        int(scene.floors["title_phone"])
        if narrow
        else max(int(scene.floors["title_floor_min"]), int(scene.floors.get("title", 25)))
    )
    group = f"franchise:{scene.franchise}"
    out: list[Primitive] = []
    kicker = scene.values["route.kicker"]
    if kicker:
        out.extend(
            text_part(
                scene,
                role="label",
                text=str(kicker),
                x=label_x,
                y=cursor,
                w=label_w,
                h=10,
                size=scene.floors["kicker_size"],
                cut=text_cut,
                tracking=token.kicker_tracking_px or 0.0,
                caps=True,
                tone="accent",
                group=f"{group}:kicker",
            )
        )
        cursor += scene.floors["kicker_advance_px"]
    title = str(scene.values["entry.series"])
    lines = _lines(title, label_w, size, cut, display_tracking, limit=2)
    for index, line in enumerate(lines):
        out.extend(
            text_part(
                scene,
                role="title",
                text=line.text,
                x=label_x,
                y=cursor,
                w=min(label_w, line.width_px + scene.floors["label_width_pad_px"]),
                h=size + scene.floors["label_height_pad_px"],
                size=size,
                cut=cut,
                tracking=display_tracking,
                franchise=scene.franchise if index == 0 else "",
                group=f"{group}:title",
                slot="follower",
                lines=[TextLine(text=line.text, width_px=line.width_px)],
            )
        )
        cursor += size + scene.floors["label_height_pad_px"]
    out.extend(
        text_part(
            scene,
            role="label",
            text=str(scene.values["entry.batch"]),
            x=label_x,
            y=cursor + scene.floors["follower_meta_gap_px"],
            w=label_w,
            h=13,
            size=scene.floors["follower_meta_size_phone" if narrow else "follower_meta_size"],
            cut=text_cut,
            tone="paper",
            group=f"{group}:meta",
        )
    )
    native = scene.values["entry.native"]
    if native:
        out.extend(
            text_part(
                scene,
                role="label",
                text=str(native),
                x=label_x,
                y=cursor + scene.floors["follower_native_gap_px"],
                w=label_w,
                h=11,
                size=scene.floors["native_size_phone" if narrow else "native_size"],
                cut=text_cut,
                tone="paper",
                group=f"{group}:native",
            )
        )
    return out


def _half(scene: Scene, primitive: StylePrimitive) -> tuple[int, int, int]:
    """Which half a layer owns, from the style row's slot."""
    half = scene.frame.width_px // 2
    index = 1 if primitive.slot == "right" else 0
    return index, half, index * half


def _franchise_of(entry: Entry) -> str:
    return entry.series_id or entry.entry_id


def diptych_ground(primitive: object, scene: Scene) -> list[Primitive]:
    """One navy plane behind both posters, never a second ground authority."""
    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    part = Primitive(
        type="rule",
        x_px=0,
        y_px=0,
        w_px=scene.frame.width_px,
        h_px=scene.frame.height_px,
        role="ground",
        tone=primitive.tone or "stock",
        group_id="sky:colour_field",
    )
    return emit(primitive, scene, part, entry=scene.rows[0])


def diptych_poster(primitive: object, scene: Scene) -> list[Primitive]:
    """One show's cover owns one half at its own honest pixels."""
    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    index, half, x0 = _half(scene, primitive)
    entry = scene.rows[index] if len(scene.rows) > index else scene.rows[0]
    cover = entry.picture
    capacity = of(cover).capacity if cover is not None else None
    native_w = capacity.px_w if capacity is not None else None
    native_h = capacity.px_h if capacity is not None else None
    if cover is None or not cover.url or native_w is None or native_h is None:
        return []
    width = min(native_w, half)
    height = round(width * native_h / native_w)
    part = _picture(
        entry,
        cover,
        x=x0,
        y=0,
        w=width,
        h=height,
        role="picture",
        slot="lead",
        franchise="",
        group=f"franchise:{_franchise_of(entry)}",
    )
    return emit(primitive, scene, part, entry=entry)


def diptych_numeral(primitive: object, scene: Scene) -> list[Primitive]:
    """The newest aired episode of this half's show, cut from its own art."""
    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    index, half, x0 = _half(scene, primitive)
    entry = scene.rows[index] if len(scene.rows) > index else scene.rows[0]
    narrow = scene.frame.width_px < 500
    floors = scene.floors
    text = f"{entry.episode:02d}" if entry.episode is not None else ""
    x = x0 + required_floor(floors, "diptych_numeral_x", narrow)
    w = required_floor(floors, "diptych_numeral_w", narrow)
    # The one crossing and one monumental mark belong to the left half; the
    # right numeral is the same cut at half scale, not a second spectacle.
    return _numeral(
        primitive,
        scene,
        entry=entry,
        x=x,
        y=required_floor(floors, "diptych_numeral_y", narrow),
        w=min(w, half - x + x0),
        h=required_floor(floors, "diptych_numeral_h", narrow),
        size=required_floor(floors, "diptych_numeral_size", narrow),
        text=text,
        line_px=w,
        group=f"franchise:{_franchise_of(entry)}:numeral",
        cross=index == 0,
    )


def diptych_lockup(primitive: object, scene: Scene) -> list[Primitive]:
    """Title and meta under each half's poster, on the quiet navy field."""
    if not isinstance(primitive, StylePrimitive):
        raise FlowError("a composition holds only typed primitives")
    index, half, x0 = _half(scene, primitive)
    entry = scene.rows[index] if len(scene.rows) > index else scene.rows[0]
    narrow = scene.frame.width_px < 500
    floors = scene.floors
    token = token_for(scene.style, scene.route)
    words = values_for([entry], scene.style, scene.direction, scene.route, len(scene.rows))
    x = x0 + required_floor(floors, "diptych_title_x", narrow)
    y = required_floor(floors, "diptych_title_y", narrow)
    size = required_floor(floors, "diptych_title_size", narrow)
    width = half - 2 * (x - x0) - 8
    lines = _lines(str(words["entry.series"]), width, size, token.cuts["display"], 0.0, limit=2)
    out: list[Primitive] = []
    if index == 0:
        out.extend(
            text_part(
                scene,
                role="masthead",
                text=str(words["label.paper.name"]),
                x=x,
                y=18,
                w=width,
                h=28,
                size=23,
                cut=token.cuts["display"],
                slot="lead",
                primitive=None,
            )
        )
    out.extend(
        text_part(
            scene,
            role="title",
            text=" ".join(line.text for line in lines),
            x=x,
            y=y,
            w=width,
            h=size * len(lines) + 4,
            size=size,
            cut=token.cuts["display"],
            lines=[TextLine(text=line.text, width_px=line.width_px) for line in lines],
            franchise=_franchise_of(entry),
            group=f"franchise:{_franchise_of(entry)}:title",
            slot="lead",
            primitive=None,
        )
    )
    out.extend(
        text_part(
            scene,
            role="label",
            text=str(words["entry.batch"]),
            x=x,
            y=y + size * len(lines) + 8,
            w=width,
            h=12,
            size=floors.get("lead_meta_size", 12),
            cut=token.cuts["text"],
            group=f"franchise:{_franchise_of(entry)}:meta",
            slot="lead",
            primitive=None,
        )
    )
    return out
