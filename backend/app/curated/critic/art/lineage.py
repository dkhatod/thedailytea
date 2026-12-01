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

from app.curated.contracts.form_marks import FormMarks
from app.curated.contracts.page_plan import Page

from ..rules.base import Context, RuleRow
from .base import is_hex, palette_values, picture_colours, picture_facts, row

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
    """The colours the paper may draw anywhere: the house hand's and the Looks'."""
    colours = {
        value.lower() for value in ctx.style.tokens.colours.values() if isinstance(value, str)
    }
    for look in ctx.style.looks:
        for name in ("stock", "ink", "accent", "accent_paper", "paper", "second"):
            value = getattr(look, name, None)
            if isinstance(value, str) and value.startswith("#"):
                colours.add(value.lower())
    colours |= set(palette_values(ctx.plan.palette)) | set(palette_values(ctx.plan.print_palette))
    return colours


def traced(ctx: Context, page: Page) -> set[str]:
    """Every colour this page may print: the house hand's, plus its own pictures'."""
    colours = set(community(ctx))
    for primitive in page.primitives:
        if primitive.type == "picture":
            colours |= set(picture_colours(picture_facts(ctx, primitive)))
    return colours


def _stated(page: Page) -> Iterator[tuple[str, str, FormMarks]]:
    """Every colour a page's primitives state, with the field that carries it."""
    for primitive in page.primitives:
        form = primitive.form
        if form is None:
            continue
        for name in FORM_COLOURS:
            value = getattr(form, name, None)
            if is_hex(value):
                yield name, value.lower(), form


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
    """Whether any picture this page prints states a measured palette."""
    return any(
        any(True for _tone in picture_colours(picture_facts(ctx, primitive)))
        for primitive in page.primitives
        if primitive.type == "picture"
    )


__all__ = ["FORM_COLOURS", "community", "lineage", "traced"]
