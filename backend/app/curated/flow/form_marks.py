"""Compile one `FormDirection` to marks on the primitives the reader already draws.

No form has a branch here. The record names the element, the facts, the floors and the
codes; this module resolves them against the plan's primitives and its edition's facts.
`Primitive.type` stays closed (ADR-0088 amendment 15 §2).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from app.curated.contracts.common import contrast_ratio, mix
from app.curated.contracts.editorial import ArtDirection
from app.curated.contracts.facts import ItemFacts, Picture
from app.curated.contracts.form_grammar import FormDirection, Plane
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.form_route import FormRouteError
from app.curated.contracts.page_plan import PagePlan, Primitive
from app.curated.contracts.palette import muted_ink
from app.curated.contracts.picture_facts import of
from app.curated.contracts.style import Style

from .form_method import chord_of, house_night

#: The drawn role that carries each named element. A numeral is a text primitive with
#: an accent role, never a title or a second primitive type.
ELEMENT_ROLE = {
    "title": "title",
    "episode.numeral": "numeral",
    "picture.lead": "picture",
    "band.rule": "rule",
    "kicker": "label",
}

#: Which existing role stands for each plane when the mark is placed.
PLANE_ROLES: dict[Plane, tuple[str, ...]] = {
    "atmosphere": ("ground", "rule", "picture"),
    "art": ("picture", "rule"),
    "type": ("title", "numeral", "label", "body"),
}


def validate_form_marks(primitives: Sequence[Primitive]) -> None:
    """One crossing and one monumental, counted on the marks the plan actually carries."""
    for mark, code in (
        ("cross", "art.second_crossing"),
        ("monumental", "art.second_monumental"),
    ):
        count = sum(
            1 for primitive in primitives if primitive.form and getattr(primitive.form, mark)
        )
        if count > 1:
            raise FormRouteError(code, {"count": count})


def compile_form_marks(
    direction: FormDirection,
    primitives: Sequence[Primitive],
    facts: Mapping[str, ItemFacts],
    *,
    ground: str = "#ffffff",
    cross: bool = True,
    hero_page: bool = True,
    night: str,
) -> list[Primitive]:
    """Stamp the five decisions on existing primitives, in document order.

    `cross` is the hero page's one crossing numeral. A koma wall has no hero, so its
    cells' numerals are plain: a cut glyph in a panel would read as a broken figure.
    `hero_page` is False on furniture pages the incumbent form letters (the cover,
    the contents): they keep the form's hand but own no hero element, so no crossing
    or monumental mark is manufactured there by promoting their first label.
    `night` is the style's house night, which a work with no usable art prints as its chord.
    """
    out = list(primitives)
    hero = next(iter(facts.values()), None)
    picture = _typed_value(direction.fill.source, hero)
    colour = _typed_value(direction.fill.colour, hero)
    # A follower's band takes its own chord from its own show's art; an unattributed
    # primitive belongs to the lead, the hero of this routed form.
    by_entry = {entry.entry_id: entry for item in facts.values() for entry in item.entries}
    for item in facts.values():
        for entry in item.entries:
            if entry.series_id:
                # A composed band is keyed by franchise, not by one episode id.
                by_entry.setdefault(entry.series_id, entry)
    lead_entry = next(iter(by_entry.values()), None)

    used: set[int] = set()
    for plane in direction.plane.order:
        index = _plane_index(plane, out, used)
        if index is None:
            continue
        used.add(index)
        values: dict[str, object] = {"plane": plane}
        if plane == "art":
            values.update(
                {
                    "art_area_pct": direction.plane.art_area_pct,
                    "bleed": direction.plane.bleed,
                    "rhythm": direction.plane.rhythm,
                }
            )
        elif plane == "atmosphere" and out[index].role == "ground":
            values.update(
                {
                    "art_area_pct": direction.plane.art_area_pct,
                    "bleed": direction.plane.bleed,
                    "treatment": direction.plane.treatment,
                }
            )
        out[index] = _stamp(out[index], direction, **values)

    element = direction.plane.cross.element if direction.plane.cross is not None else None
    focal_index = (
        _element_index(element, out) if cross and hero_page and element is not None else None
    )
    if focal_index is not None and out[focal_index].slot in ("follower", "index"):
        # A koma cell's numeral is a panel, not the hero's crossing mark: cutting its foot
        # would read as a broken figure on the wall.
        focal_index = None
    if focal_index is not None:
        out[focal_index] = _stamp(
            out[focal_index],
            direction,
            cross=True,
            _role=ELEMENT_ROLE[element],  # type: ignore[index]
        )

    # One fill decision is stamped on the picture and on the numeral that borrows
    # it. The reader never looks up a fact or chooses an image; both boxes carry the
    # stated values, and a no-art day carries only the fallback.
    fill_values: dict[str, object] = {
        "fill_fallback": direction.fill.fallback,
        "fill_treatment": direction.fill.treatment,
    }
    if isinstance(picture, Picture):
        fill_values["fill_src"] = direction.fill.source
        focus = of(picture).capacity.focus
        if focus is not None:
            fill_values["fill_focal"] = focus
            fill_values["focal"] = focus
    if isinstance(colour, str):
        fill_values["fill_colour"] = colour

    picture_index = next(
        (index for index, primitive in enumerate(out) if primitive.role == "picture"), None
    )
    if picture_index is not None:
        out[picture_index] = _stamp(out[picture_index], direction, **fill_values)

    monumental_index = (
        _element_index(direction.scale.monumental, out) if hero_page else None
    )
    if monumental_index is not None:
        monumental = out[monumental_index]
        # A picture and a numeral each own their fill decision: the numeral's is made
        # where it is drawn, against the plane's measured contrast, so a refusal here
        # cannot be undone by a later stamp (`numeral.contrast_low`, L2.2).
        keeps_its_own_fill = monumental.role in ("picture", "numeral")
        out[monumental_index] = _stamp(
            monumental,
            direction,
            monumental=True,
            scale_role=direction.scale.monumental_role,
            _role=ELEMENT_ROLE[direction.scale.monumental],
            **({} if keeps_its_own_fill else fill_values),
        )

    tint = _tint(colour, ground, direction)
    for index, primitive in enumerate(out):
        if primitive.type == "text" and tint is not None:
            out[index] = _stamp(primitive, direction, tint=tint)

    # The scrim's width is the SHAPE's own (it states the column its type stands in);
    # the form compiler never overwrites a stated width with the direction's token.
    palette_values = {"feather_px": direction.palette.feather_px}
    for index, primitive in enumerate(out):
        entry = by_entry.get(primitive.picture_item_id or "", lead_entry)
        chord = chord_of(entry, direction, night=night) if entry is not None else None
        if chord is None:
            continue
        values: dict[str, object] = {
            "night": chord.night,
            "accent": chord.accent,
            "ink": chord.ink,
            **palette_values,
        }
        # The shape states its own scrim side (a koma panel's band is at its foot); the
        # form never overwrites a stated side with the direction's token (the L2.6 trap).
        if not (primitive.form is not None and primitive.form.scrim_px):
            values["scrim_side"] = (
                "right" if primitive.slot == "lead" else direction.palette.scrim_side
            )
        out[index] = _stamp(primitive, direction, **values)

    kicker_index = next(
        (
            index
            for index, primitive in enumerate(out)
            if primitive.role == "label" and (primitive.group_id or "").endswith("kicker")
        ),
        None,
    )
    if kicker_index is None:
        # A shape that prints its head as the masthead and no label still carries the
        # desk's kicker: the page's head is where a kicker stands when it stands anywhere.
        kicker_index = next(
            (
                index
                for index, primitive in enumerate(out)
                if primitive.role in ("label", "masthead")
            ),
            None,
        )
    if kicker_index is not None:
        out[kicker_index] = _stamp(out[kicker_index], direction, kicker=direction.kicker.code)
    return out


def apply_form_marks(
    plan: PagePlan, art: ArtDirection, facts: Mapping[str, ItemFacts], style: Style
) -> PagePlan:
    """Stamp each form on the pages it speaks for, once, before the reader draws it.

    A form is a desk's letterhead: it marks that desk's own pages and never repaints another
    department's (EXTENSIBILITY-GAPS G16). A page that is no desk's — the cover, the contents,
    More, the colophon, or a page two departments share — carries the edition's own form, the
    incumbent `art.route`, so the paper's furniture keeps one hand whatever the day's desks do.
    """
    if not art.forms:
        return plan
    route_of = {row.route_id: row.desk_id for row in style.form_routes}
    incumbent = art.route.route_id if art.route is not None else None
    pages = []
    for page in plan.pages:
        primitives = list(page.primitives)
        for direction in art.forms:
            if page.desk:
                if route_of.get(direction.route_id) != page.desk:
                    continue
            elif direction.route_id != incumbent:
                continue
            primitives = compile_form_marks(
                direction,
                primitives,
                facts,
                ground=plan.palette.paper,
                hero_page=bool(page.desk),
                night=house_night(style),
            )
            validate_form_marks(primitives)
        pages.append(page.model_copy(update={"primitives": primitives}))
    return plan.model_copy(update={"pages": pages})


def _typed_value(path: str | None, item: ItemFacts | None) -> object:
    """Resolve a stated fact path from a typed item, or answer absence."""
    if path is None or item is None:
        return None
    root, _, field = path.partition(".")
    if root == "facts":
        return getattr(item, field, None)
    if root == "entry":
        return next(
            (
                getattr(entry, field)
                for entry in item.entries
                if getattr(entry, field, None) is not None
            ),
            None,
        )
    return None


def _plane_index(plane: Plane, primitives: Sequence[Primitive], used: set[int]) -> int | None:
    for role in PLANE_ROLES[plane]:
        for index, primitive in enumerate(primitives):
            if index not in used and primitive.role == role:
                return index
    return next((index for index in range(len(primitives)) if index not in used), None)


def _element_index(element: str | None, primitives: Sequence[Primitive]) -> int | None:
    if element is None or element not in ELEMENT_ROLE:
        return None
    role = ELEMENT_ROLE[element]
    for index, primitive in enumerate(primitives):
        if primitive.role == role:
            return index
    if role == "numeral":
        # A lead that states no numeral may still mark its first label. A gallery sheet
        # (`slot=index`) does not: promoting its desk line would print a second lead.
        if any(primitive.slot == "index" for primitive in primitives):
            return None
        for wanted in ("label", "body"):
            for index, primitive in enumerate(primitives):
                if primitive.role == wanted:
                    return index
    return None


def _tint(colour: object, ground: str, direction: FormDirection) -> str | None:
    """Temper the hero's stated colour into one chord, never past the contrast floor.

    Mixing a light hero tint toward a light ground cannot clear 4.5:1. When that
    happens the hue is kept but its channels step toward black, so the printed
    pixel — not just the declared colour — clears the floor.
    """
    if not isinstance(colour, str):
        return None
    tempered = mix(ground, colour, direction.palette.spread)
    if contrast_ratio(tempered, ground) >= direction.palette.contrast_floor:
        return tempered
    for share in range(95, -1, -5):
        darker = "#" + "".join(
            f"{int(colour[at : at + 2], 16) * share // 100:02x}" for at in (1, 3, 5)
        )
        if contrast_ratio(darker, ground) >= direction.palette.contrast_floor:
            return darker
    return muted_ink(colour, ground)


def _stamp(primitive: Primitive, direction: FormDirection, **values: object) -> Primitive:
    """Add one mark to one existing primitive, changing nothing else but a numeral role."""
    role = values.pop("_role", None)
    treatment = values.pop("treatment", None)
    base = primitive.form or FormMarks(route_id=direction.route_id, form=direction.form)
    mark = base.model_copy(update=values)
    changes: dict[str, object] = {"form": mark}
    if role is not None:
        changes["role"] = role
    if primitive.picture_scale is not None and (
        values.get("plane") == "art" or treatment is not None
    ):
        # The editor's one art decision says this picture is ground, not detail. The
        # scale fact carries that permission; the style never picks an instance.
        update: dict[str, Any] = {"role": "ground"} if values.get("plane") == "art" else {}
        if treatment is not None:
            update["treatment"] = treatment
        changes["picture_scale"] = primitive.picture_scale.model_copy(update=update)
    return primitive.model_copy(update=changes)
