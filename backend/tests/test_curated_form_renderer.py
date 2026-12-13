"""FormRoute lane 5: the reader's plan is drawn from the route, not from a form branch.

Red at lane 4: `compose_plans` stamps capability marks on the paper's old primitives but
never consumes `plan.art.route`, so no display numeral carries the stated picture, no
no-art case is honoured, and the phone numeral can run past the frame. The fixtures use
real AniList ids, colours and linked picture names; the counts are the rungs in the
house style, not invented slot quotas.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from app.curated.contracts.blocks import Picture
from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.contracts.facts import Entry
from app.curated.editor.plan import make_plan
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts

MEDIA = 195516
TITLE = "The Apothecary Diaries Season 3"
COVER = f"asset://anilist/{MEDIA}-cover.jpg"


def _cover() -> Picture:
    """The show's own cover, as the paper has it: measured pixels and a stated focal point.

    `drawn_picture` states a picture the layout will print but no focal point, and the
    contract carries the focus in `capacity` beside the pixels, so this states the one fact
    record the numeral's fill reads (C1: a picture has no second fact record).
    The palette is measured and dark against the anime desk's light stock, so the fill
    clears the form's contrast floor (L2.2): unmeasured art is refused with
    `numeral.contrast_low` and states no `fill_src` (test_curated_anime_look), which is
    not the picture-filled numeral this file's name promises.
    """
    return Picture.model_validate(
        {
            "url": COVER,
            "credit": "AniList",
            "facts": {
                "capacity": {
                    "aspect_label": "3:2",
                    "px_w": 1000,
                    "px_h": 1500,
                    "focus": (0.5, 0.4),
                },
                "affordance": {"usable_work_art": True, "refusal": None, "measured": True},
                "palette": {
                    "night": "#262626",
                    "accent": "#e4a128",
                    "ink": "#262626",
                    "chroma": 0.1,
                    "clusters": [
                        {"hex": "#262626", "share": 1.0, "L": 0.15, "C": 0.0, "H": 0.0}
                    ],
                },
            },
        }
    )


def _entries(count: int, *, art: bool = True) -> tuple[Entry, ...]:
    """The day's aired entries: the edition is dated 15 November, so they aired before it.

    `has_aired` keeps a coming episode off the release page (the paper prints what aired), so
    a fixture that dated them ahead of its own edition stated a day the paper never has.
    """
    # A crowded day is many shows, not thirteen episodes of one franchise.
    return tuple(
        Entry(
            entry_id=f"anilist:{MEDIA + index}:{10 + index}",
            series=TITLE if index == 0 else f"{TITLE} · {index + 1}",
            series_id=f"anilist:{MEDIA + index}",
            episode=10 + index,
            of=12,
            airs_at=datetime(2026, 11, 10 + index % 4, 14, 0, tzinfo=UTC),
            picture=_cover() if art else None,
            colour="#e4a128" if art else None,
        )
        for index in range(count)
    )


def _compose(count: int, *, art: bool = True) -> Any:
    item = facts("i1", kind="video", title=TITLE, minutes=10, picture=False)
    item = item.model_copy(
        update={
            "shape": "programme",
            "entries": _entries(count, art=art),
            "lead_colour": "#e4a128" if art else None,
        }
    )
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}),
        cut_rule=HOUSE_RULE,
        style=load_style(),
    )
    return compose_plans(
        style=load_style(), editorial=plan, facts={"i1": item}, frames=("a4", "phone")
    )


def _primitives(plans: Any, frame: str) -> list[Any]:
    return [primitive for page in plans.page_plans[frame].pages for primitive in page.primitives]


def test_a_picture_filled_numeral_carries_the_stated_image_and_focal_box() -> None:
    """The crossing numeral, not a decorative picture, draws the entry's own cover."""
    plans = _compose(2)
    for frame in ("a4", "phone"):
        numerals = [p for p in _primitives(plans, frame) if p.role == "numeral"]
        assert numerals, f"{frame} printed no episode numeral"
        lead = numerals[0]
        assert lead.src == "asset://anilist/195516-cover.jpg"
        assert lead.form is not None
        assert lead.form.fill_src == "entry.picture"
        assert lead.form.fill_focal == (0.5, 0.4)
        assert lead.form.cross and lead.form.monumental


def test_no_art_prints_no_fake_picture_frame() -> None:
    """An entry without art keeps its dark ground, its words and a stated fallback."""
    plans = _compose(2, art=False)
    for frame in ("a4", "phone"):
        primitives = _primitives(plans, frame)
        assert not any(p.type == "picture" and p.src for p in primitives)
        assert not any(p.role == "numeral" and p.src for p in primitives)
        assert any(p.form and p.form.fill_fallback is not None for p in primitives)
        assert any(p.role == "title" for p in primitives)


def test_the_phone_crossing_numeral_fits_its_frame() -> None:
    """The owner's cut 09 must fit on phone: fit the numeral, never crop it."""
    plans = _compose(9)
    style = load_style()
    for frame in style.frames:
        numerals = [p for p in _primitives(plans, frame.frame_id) if p.role == "numeral"]
        assert numerals, "the crossing numeral disappeared"
        for numeral in numerals:
            assert numeral.x_px >= 0 and numeral.y_px >= 0
            assert numeral.x_px + numeral.w_px <= frame.width_px, (frame.frame_id, numeral)
            assert numeral.y_px + numeral.h_px <= frame.height_px, (frame.frame_id, numeral)
    phone = next(p for p in _primitives(plans, "phone") if p.role == "numeral")
    sheet = next(p for p in _primitives(plans, "a4") if p.role == "numeral")
    assert phone.w_px < sheet.w_px, "the phone is not a shrunken sheet"


def test_one_and_thirteen_shows_draw_different_structures() -> None:
    """North star: a thin band and a crowded wall are not one squeezed template."""
    thin = _primitives(_compose(1), "a4")
    thick_plans = _compose(13)
    thick = _primitives(thick_plans, "a4")
    assert sum(p.role == "numeral" for p in thin) == 1
    # A crowded day keeps one monumental lead numeral, two full-bleed bands
    # and a gallery wall; followers carry titles, not competing numbers.
    assert sum(p.role == "numeral" for p in thick) == 1
    assert sum(p.role == "title" for p in thick) >= 13  # every show still gets its own name
    assert len(thick_plans.page_plans["a4"].pages) > 1
    assert len(thin) != len(thick)


def test_the_folio_states_the_pages_the_frame_really_printed() -> None:
    """A folio that lies about the page count is printed furniture with false facts.

    B1a: the frame is the paper's cover, then the desk's own sheets, then the back cover
    (G17), so the desk's folios count the sheets and the cover's foot counts the paper.
    """
    plans = _compose(13)
    for frame_id, plan in plans.page_plans.items():
        sheets = [page for page in plan.pages if page.desk]
        assert sheets, frame_id
        for index, page in enumerate(sheets, start=1):
            folios = [part for part in page.primitives if part.role == "folio"]
            assert len(folios) == 1, (frame_id, page.n, len(folios))
            line = " ".join(text.text for text in folios[0].lines)
            assert line.startswith("The Daily Tea")
            assert f"Watching · Anime · {index} / {len(sheets)}" in line, line
        # The cover's foot is the paper's own: its name and its page.
        cover = plan.pages[0]
        assert cover.role == "cover", (frame_id, cover.n, cover.role)
        said = [text.text for part in cover.primitives for text in part.lines or ()]
        assert "THE DAILY TEA" in said and "1" in said, said


def test_a_shape_with_routes_but_no_match_states_the_fallback() -> None:
    """A programme on another desk keeps the paper and says why with a typed reason."""
    from app.curated.contracts.style import Style
    from app.curated.styles import style_document

    item = facts("i1", kind="video", title=TITLE, minutes=10, picture=False)
    item = item.model_copy(update={"shape": "programme", "entries": _entries(2)})
    document = style_document()
    document["form_routes"][0]["predicates"] = [{"path": "entry.episode", "op": "eq", "value": 999}]
    plan = make_plan(
        edition(item, source_desks={"src1": "anime"}),
        cut_rule=HOUSE_RULE,
        style=Style.model_validate(document),
    )
    fallback = getattr(plan.art, "fallback", None)
    assert fallback is not None, "no fallback reason was emitted"
    assert fallback.code == "route.fallback"
    assert fallback.params["shape"] == "programme"
    assert plan.art.route is None and not plan.art.forms


def test_no_native_title_node_is_emitted() -> None:
    """The font is parked: the form prints the stated display title only."""
    plans = _compose(2)
    cjk = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
    for frame in ("a4", "phone"):
        lines = [line.text for primitive in _primitives(plans, frame) for line in primitive.lines]
        assert not any(cjk.search(line) for line in lines), lines
        assert not any(p.alt and cjk.search(p.alt) for p in _primitives(plans, frame))
