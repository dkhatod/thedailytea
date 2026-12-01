"""A page's shape is data, and two neighbours with one shape are one page printed twice.

ADR-0113 §4. The signature is read off placed primitives and stamped on the plan; the judge
compares neighbours, so the finding is stated on the pages the reader turns.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Literal, cast

from app.curated.contracts.page_plan import (
    Page,
    PagePlan,
    Palette,
    Primitive,
    Provenance,
    TextLine,
)
from app.curated.contracts.page_signature import signature_of
from app.curated.critic.rules import rhythm_variety


def _primitive(
    kind: Literal["text", "picture"],
    role: Literal["body", "title", "picture"],
    *,
    x: int = 74,
    w: int = 306,
) -> Primitive:
    lines = [TextLine(text="one line of the piece", width_px=w)] if kind == "text" else []
    return Primitive(
        type=kind,
        x_px=x,
        y_px=100,
        w_px=w,
        h_px=40,
        role=role,
        lines=lines,
        cut="fraunces-400-opsz44" if kind == "text" else None,
        size_px=10 if kind == "text" else None,
        line_px=14 if kind == "text" else None,
    )


def _page(n: int, *primitives: Primitive) -> Page:
    return Page(n=n, role="body", slack_px=0, primitives=list(primitives))


def _palette() -> Palette:
    return Palette(
        stock="#31423a",
        accent="#9c7538",
        paper="#f2eee4",
        ink="#1b221f",
        chalk="#efe9db",
        soft="#1b221f",
        mat="#e7dfc9",
    )


def _plan(pages: list[Page]) -> PagePlan:
    return PagePlan(
        schema_version="1",
        edition_id="probe",
        frame_id="a4",
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name="magazine",
            style_version="1",
            contract_versions={"facts": "1", "editorial": "1", "style": "1", "page_plan": "1"},
        ),
        palette=_palette(),
        pages=pages,
    )


def _context(plan: PagePlan) -> Any:
    return cast(Any, SimpleNamespace(plan=plan))


def test_a_page_states_its_shape_from_the_primitives_it_placed() -> None:
    """`primitive|columns|opener|detail`: the structure a reader meets before a word."""
    two = _page(1, _primitive("text", "body", x=74), _primitive("text", "body", x=402))
    assert signature_of(two) == "reading|2|none|none"
    one = _page(2, _primitive("text", "body"))
    # A page whose measure changes mid-page states the change; it does not hide it.
    mixed = _page(
        3,
        _primitive("text", "body", x=74),
        _primitive("text", "body", x=402),
        _primitive("text", "body", x=74),
    )
    assert signature_of(one) == "reading|1|none|none"
    assert signature_of(mixed) == "reading|2|none|none"
    head = _page(4, _primitive("text", "title"))
    assert signature_of(head) == "reading|1|head|none"


def test_a_plate_and_a_column_are_different_shapes() -> None:
    """The first picture's share of the measure is the detail that makes two pages differ."""
    column = _page(1, _primitive("text", "body"), _primitive("picture", "picture", w=200))
    plate = _page(2, _primitive("text", "body"), _primitive("picture", "picture", w=600))
    assert signature_of(column).endswith("|column"), signature_of(column)
    assert signature_of(plate).endswith("|plate"), signature_of(plate)


def test_the_plan_stamps_every_page_it_places() -> None:
    """A plan states each page's shape, so a flatplan can prefer a different one."""
    plan = _plan(
        [_page(1, _primitive("text", "body")), _page(2, _primitive("text", "body", x=402))]
    )
    assert [page.shape for page in plan.pages] == ["reading|1|none|none", "reading|1|none|none"]


def test_two_neighbouring_pages_with_one_shape_are_one_page_repeated() -> None:
    """The finding: `rhythm.repeat` names both pages and the shape they share."""
    plan = _plan([_page(1, _primitive("text", "body")), _page(2, _primitive("text", "body"))])
    rows = rhythm_variety.repeat(_context(plan))
    assert [row.code for row in rows] == ["rhythm.repeat"]
    assert rows[0].page == 2
    assert rows[0].params["previous"] == 1
    assert rows[0].params["shape"] == "reading|1|none|none"


def test_two_pages_that_differ_earn_no_finding() -> None:
    """A two-column page beside a one-column page is not a repeat."""
    plan = _plan(
        [
            _page(1, _primitive("text", "body")),
            _page(2, _primitive("text", "body", x=74), _primitive("text", "body", x=402)),
        ]
    )
    assert rhythm_variety.repeat(_context(plan)) == []


def test_furniture_pages_are_not_reading_pages() -> None:
    """The cover and the contents may share a structure; the reader is not asked to read twice."""
    cover = Page(n=1, role="contents", slack_px=0, primitives=[_primitive("text", "body")])
    again = Page(n=2, role="contents", slack_px=0, primitives=[_primitive("text", "body")])
    assert rhythm_variety.repeat(_context(_plan([cover, again]))) == []
