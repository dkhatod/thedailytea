"""Colour lineage: every fill on a page traces to the art's palette or the house tokens.

`docs/art-direction.md` §2: "The paper has no decorative colour. Every colour on a page that
is not the house ink or the house stock comes from one of two places: a picture on that page,
from its measured palette; the section's own colour, used as an accent only." And the check:
"every fill on a composed page traces to a picture palette on the same page, a section token
or a house token. A colour with no lineage is an error."

The plan states every colour the reader draws, so the rule reads two families:

- **A stated hex on a primitive** (`FormMarks`): a numeral's fill, its refused fill's ink, a
  tint, a ground's night, accent or ink. Each must be in the page's traced set.
- **A page's own palette** (`Page.palette`): the palette a poster takes from its show. Each
  of its colours must be the same show's measured tone.

The traced set is the style's house colours, its Looks' palettes, the plan's own palette and
the measured palettes of the pictures that page prints. Nothing else: a colour that is
"nearly" one of those is a colour with no lineage.
"""

from __future__ import annotations

from collections.abc import Iterator

from app.curated.contracts.common import chord_for, mount_tint
from app.curated.contracts.facts import ItemFacts
from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import Page
from app.curated.contracts.palette import palette_for_look

from ..rules.base import Context, RuleRow
from .base import (
    is_hex,
    item_pictures,
    named_items_of,
    palette_values,
    picture_colours,
    picture_facts,
    row,
)

#: The form fields that carry a colour the reader draws. A field added to `FormMarks` must
#: be read here, or a fill could pass unmeasured; the test that guards this names both.
FORM_COLOURS: tuple[str, ...] = (
    "fill_colour",
    "fill_ink",
    "tint",
    "night",
    "accent",
    "ink",
)


def community(ctx: Context) -> set[str]:
    """The colours the paper may draw anywhere: the house hand's and every Look's palette.

    A Look's palette is a section's own colour (art-direction §2), resolved by the one
    resolution the plan itself reads (`contracts/palette.palette_for_look`), so a page in a
    department's Look prints its mounts, mutes and rule tones with lineage. The house sheet's
    own colours are read directly: a colour that is no Look's is still the house's.
    """
    colours = {
        value.lower() for value in ctx.style.tokens.colours.values() if isinstance(value, str)
    }
    for look in ctx.style.looks:
        colours |= set(palette_values(palette_for_look(ctx.style, look)))
    colours |= set(palette_values(ctx.plan.palette)) | set(palette_values(ctx.plan.print_palette))
    return colours


def traced(ctx: Context, page: Page) -> set[str]:
    """Every colour this page may print: the house hand's, its own art's, its derived tones.

    The art is the page's own pictures and its own entries': a two-page feature prints its
    photographs on the first page and takes the article's colour on both (D161), and a
    desk's band states the colour its show states. The derived tones are the two recipes the
    plan resolves from those colours — the mount and the form's chord — so a colour the page
    derives from art it may print has a lineage, and one derived from anything else has none.
    """
    colours = set(community(ctx)) | named_colours(ctx, page)
    return colours | derived(ctx, colours, page)


def named_colours(ctx: Context, page: Page) -> set[str]:
    """The measured tones of the pictures a page prints, and of the art its entries state.

    The stated colours are the entry's own (`Entry.colour`), the one art fact a desk's band
    carries when its key art has not been decoded: a colour the source stated, so the chord
    mixed from it has a lineage back to the work, not to the house's fallback.
    """
    colours: set[str] = set()
    for primitive in page.primitives:
        if primitive.type == "picture":
            colours |= set(picture_colours(picture_facts(ctx, primitive)))
    for item in named_items(ctx, page):
        for picture in item_pictures(item):
            colours |= set(picture_colours(picture))
        for entry in item.entries:
            # A band's own art: the picture and the banner its chord is measured from, and
            # the colour the source stated for it when no decode has run (`Entry.colour`).
            for picture in (entry.picture, entry.banner):
                if picture is not None:
                    colours |= set(picture_colours(picture.facts))
            if is_hex(entry.colour):
                colours.add(entry.colour.lower())
    return colours


def named_items(ctx: Context, page: Page) -> list[ItemFacts]:
    """The items a page names: its features, and every item a primitive points at.

    One work may be stated by several items — each episode of a show captured the same cover
    — so a key resolves to all of them. The flow picks one to print; the judge must hold every
    copy's measurement, or a page is called untraceable while another item states its art.
    """
    keys = [
        *page.feats,
        *(one.item_id for one in page.primitives),
        *(one.picture_item_id for one in page.primitives),
    ]
    found: dict[str, ItemFacts] = {}
    for key in keys:
        for item in named_items_of(ctx, key):
            found[item.item_id] = item
    return list(found.values())


def derived(ctx: Context, allowed: set[str], page: Page) -> set[str]:
    """The colours the plan derives from colours this page may already print.

    Two recipes resolve a colour the page draws without measuring one: the mount an accent
    is tinted into (`contracts/common.mount_tint`) and the chord a show's art is mixed into
    (`contracts/common.chord_for`). Both are re-derived exactly, from a parent the page may
    print; a parent it may not print leaves the recipe's output untraceable, so this widens
    what a page may state by one recipe, never by a colour that came from nowhere.
    """
    return _mounts(allowed, page) | _chords(ctx, allowed, page)


def _mounts(allowed: set[str], page: Page) -> set[str]:
    """The mounts the page's own palette tints from parents it may print."""
    palette = page.palette
    if palette is None:
        return set()
    out: set[str] = set()
    for ground, accent, chalk in (
        (palette.paper, palette.accent_paper, palette.ink),
        (palette.stock, palette.accent, palette.chalk),
    ):
        if not all(is_hex(value) and value.lower() in allowed for value in (ground, accent, chalk)):
            continue
        out.add(mount_tint(ground, accent, chalk))
    return out


def _chords(ctx: Context, allowed: set[str], page: Page) -> set[str]:
    """The night, accent and ink of every form chord one of the page's colours mixes into."""
    directions = {one.route_id: one for one in ctx.editorial.art.forms} if ctx.editorial.art else {}
    out: set[str] = set()
    for primitive in page.primitives:
        form = primitive.form
        if form is None or not all(is_hex(v) for v in (form.night, form.accent, form.ink)):
            continue
        stated = (str(form.night).lower(), str(form.accent).lower(), str(form.ink).lower())
        direction = directions.get(form.route_id)
        floor = direction.palette.contrast_floor if direction is not None else 4.5
        spread = direction.palette.spread if direction is not None else 0.08
        if any(
            (chord.night, chord.accent, chord.ink) == stated
            for chord in (
                chord_for(parent, contrast_floor=floor, spread=spread)
                for parent in allowed
                if is_hex(parent)
            )
        ):
            out |= set(stated)
    return out


def _stated(page: Page) -> Iterator[tuple[str, str, FormMarks]]:
    """Every colour a page's primitives state, with the field that carries it."""


def _stated(page: Page) -> Iterator[tuple[str, str, FormMarks | None]]:
    """Every colour a page's primitives state, with the field that carries it.

    Three families now (ADR-0122 item 5): the form marks a recipe stamps, a shape's own
    measured fill or stroke, and a tone filter's two inks. A colour printed through any of
    them must trace to the page's art, its section token or the house hand, or the finding
    names the field — the reader draws these as surely as it draws a numeral's fill.
    """
    for primitive in page.primitives:
        form = primitive.form
        if form is not None:
            for name in FORM_COLOURS:
                value = getattr(form, name, None)
                if is_hex(value):
                    yield name, value.lower(), form
        for index, mark in enumerate(primitive.shape):
            for name in ("fill_hex", "stroke_hex"):
                value = getattr(mark, name, None)
                if is_hex(value):
                    yield f"shape[{index}].{name}", value.lower(), form
        treatment = primitive.filter
        if treatment is not None:
            for name in ("dark_hex", "light_hex", "ink_hex"):
                value = getattr(treatment, name, None)
                if is_hex(value):
                    yield f"filter.{name}", value.lower(), form


def lineage(ctx: Context) -> list[RuleRow]:
    """Every stated colour a page cannot trace, and one count of the pages it could not read.

    A page that states its own palette but prints no measured picture is not "untraceable":
    it is unmeasured, because the tones it may copy are the ones the facts hold. The rule
    says so once for the edition rather than once per colour: a judge that cannot see the art
    must not report a pass, and must not report a verdict either.
    """
    rows: list[RuleRow] = []
    unmeasured: list[int] = []
    for page in ctx.plan.pages:
        allowed = traced(ctx, page)
        for name, value, _form in _stated(page):
            if value not in allowed:
                rows.append(row(ctx, "lineage.untraceable", page.n, field=name, colour=value))
        if page.palette is None:
            continue
        missing = [value for value in palette_values(page.palette) if value not in allowed]
        if not missing:
            continue
        if not _measured_pictures(ctx, page):
            unmeasured.append(page.n)
            continue
        for value in missing:
            rows.append(row(ctx, "lineage.untraceable", page.n, field="palette", colour=value))
    if unmeasured:
        rows.append(
            row(ctx, "lineage.unmeasured", None, pages=len(set(unmeasured)), page_n=min(unmeasured))
        )
    return rows


def _measured_pictures(ctx: Context, page: Page) -> bool:
    """Whether any picture this page or its entries state a measured palette."""
    return bool(named_colours(ctx, page))


__all__ = ["FORM_COLOURS", "community", "derived", "lineage", "traced"]
