"""The plan is the contract: material, moves, formats, and the fit loop.

These tests protect the seams that make the generator tunable: a plan stores scales, a
format owns pixels, a move is admitted by material, and a page never mixes items.
"""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

import pytest
from composition_workbench import plan as plan_mod
from composition_workbench.model import Item
from composition_workbench.plan import (
    FORMATS,
    MOVES,
    fit,
    plan_edition,
    profile,
    quiet_items,
    render,
)

S3 = "https://substack-post-media.s3.amazonaws.com/public/images/"


def image(name: str, *, caption: str = "", alt: str = "") -> dict:
    return {"kind": "image", "url": f"{S3}{name}.jpg", "caption": caption, "alt": alt}


def paragraph(text: str) -> dict:
    return {"kind": "paragraph", "text": text}


def item(item_id: str = "a", *, pictures: int = 2, blocks: int = 8) -> Item:
    body = [image(f"{item_id}{n}") for n in range(pictures)]
    body += [paragraph(f"{item_id} paragraph {n} " * 12) for n in range(blocks)]
    return Item(id=item_id, title=f"Story {item_id}", source="test", body=tuple(body))


@pytest.fixture(autouse=True)
def aspects(monkeypatch: pytest.MonkeyPatch) -> None:
    aspects_map: dict[str, float] = {}
    monkeypatch.setattr(plan_mod, "ASPECTS", aspects_map)
    aspects_map.update({f"{S3}a{n}.jpg": 1.5 for n in range(10)})
    aspects_map.update({f"{S3}b{n}.jpg": 1.5 for n in range(10)})
    aspects_map.update({f"{S3}c{n}.jpg": 1.5 for n in range(10)})
    aspects_map.update({f"{S3}quiet{n}.jpg": 1.5 for n in range(10)})


def _markup(html: str) -> str:
    """Only the body: the CSS names the same classes and would fool a string search."""
    return html.split("</style>", 1)[1]


def _sheet(html: str, folio: str) -> str:
    body = _markup(html).split("<figure class=\"sheetframe\">")
    for chunk in body:
        if chunk.startswith(f'<div class="sheet" data-page="{folio}"'):
            return chunk
    raise AssertionError(f"sheet {folio} not found")



# ------------------------------------------------------------------- the plan

def test_a_plan_stores_scales_not_pixels() -> None:
    plan = plan_edition([item("a"), item("b")], "test")
    blob = json.dumps([spec.__dict__ for page in plan.pages for spec in page.moves])
    assert "px" not in blob
    assert plan.voice == "spread"
    assert plan.format in FORMATS


def test_the_same_plan_renders_at_every_format() -> None:
    items = {i.id: i for i in [item("a"), item("b")]}
    plan = plan_edition(list(items.values()), "test")
    for fmt in FORMATS.values():
        html = render(plan, items, fmt)
        assert f"width:{fmt.width}px" in html
        assert f"height:{fmt.height}px" in html


def test_a_format_derives_its_own_type_and_columns() -> None:
    phone, a4 = FORMATS["phone"], FORMATS["a4"]
    assert phone.columns == 1
    assert a4.columns >= 2
    assert phone.display_pt < a4.display_pt
    assert phone.measure < a4.measure


def test_planning_is_deterministic() -> None:
    items = [item("a"), item("b"), item("c")]
    first = plan_edition(items, "test")
    second = plan_edition(items, "test")
    assert [p.item_id for p in first.pages] == [p.item_id for p in second.pages]
    assert [m.kind for p in first.pages for m in p.moves] == [
        m.kind for p in second.pages for m in p.moves
    ]


# ------------------------------------------------------------------ material

def test_moves_are_admitted_only_when_the_material_supports_them() -> None:
    quiet = quiet_items()["quiet"]
    prof = profile(quiet)
    assert not MOVES["plate"].fits(prof)
    assert not MOVES["strip"].fits(prof)
    rendered = _markup(render(plan_edition([quiet], "quiet"), {"quiet": quiet}, FORMATS["a4"]))
    assert "pl-plate" not in rendered
    assert "pl-strip" not in rendered


def test_a_page_prints_one_item_and_never_borrows_another() -> None:
    items = {i.id: i for i in [item("a"), item("b"), item("c")]}
    plan = plan_edition(list(items.values()), "test")
    for page in plan.pages:
        if page.item_id is None:
            continue
        html = render(plan, items, FORMATS["a4"])
        sheet = _sheet(html, page.folio)
        own = items[page.item_id].title
        assert own in sheet
        others = [i.title for i in items.values() if i.id != page.item_id]
        for title in others:
            assert title not in sheet


# --------------------------------------------------------------------- notes

def test_the_note_follows_the_blocks_that_printed() -> None:
    items = {"a": item("a", blocks=8)}
    plan = plan_edition(list(items.values()), "test")
    html = render(plan, items, FORMATS["a4"])
    for page in plan.pages:
        if page.item_id is None:
            continue
        sheet = _sheet(html, page.folio)
        note = re.search(r"(Excerpt · blocks (\d+) to (\d+) of (\d+)|End · complete story)", sheet)
        assert note is not None
        printed = len(re.findall(r"<p>", sheet))
        if note.group(2):
            assert int(note.group(3)) - int(note.group(2)) + 1 == printed


# ----------------------------------------------------------------------- fit

def test_the_fit_loop_removes_text_until_the_page_fits() -> None:
    items = {"a": item("a", blocks=8)}
    plan = plan_edition(list(items.values()), "test")
    calls = {"n": 0}

    def measure(_path: Path) -> list[dict]:
        calls["n"] += 1
        if calls["n"] < 3:
            return [{"page": "1", "belowBoundary": 4}]
        return [{"page": "1", "belowBoundary": 0}]

    out = Path(tempfile.mkdtemp()) / "plan-fit.html"
    fitted, report = fit(plan, items, FORMATS["a4"], out_html=out, measure=measure)
    opening = fitted.pages[0]
    counts = [m.params["count"] for m in opening.moves if m.kind == "columns"]
    assert counts and counts[0] < 4
    assert report[0]["belowBoundary"] == 0


def test_fit_reports_a_page_it_cannot_fix() -> None:
    items = {"a": item("a", blocks=8)}
    plan = plan_edition(list(items.values()), "test")

    def measure(_path: Path) -> list[dict]:
        return [{"page": "1", "belowBoundary": 9}]

    fitted, report = fit(
        plan, items, FORMATS["a4"], out_html=Path(tempfile.mkdtemp()) / "plan-fit-bad.html",
        measure=measure, rounds=2,
    )
    assert report[0]["belowBoundary"] == 9
    counts = [m.params["count"] for m in fitted.pages[0].moves if m.kind == "columns"]
    assert counts == [2]  # 4 -> 3 -> 2, and the loop stops rather than clipping
