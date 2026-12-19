"""A read offers its own next picture the vacant column beside its last words."""

from types import SimpleNamespace

import pytest

from app.curated.flow.pages import page_end
from tests.curated_editor_fixtures import edit, edition
from tests.test_curated_page_end import (
    CUTS,
    FOOT,
    STORY,
    STYLE,
    _closing_paper,
    _line,
    _overlaps,
    _tail_after_a_break,
)


def _case(story: str = STORY):
    mark = _line(x_px=74, y_px=800, w_px=306, h_px=189, group="body:4", mark=True)
    other = _line(x_px=74, y_px=107, w_px=306, h_px=675, group="body:2")
    paper = _closing_paper(mark, other)
    item, _ = _tail_after_a_break()
    item = item.model_copy(update={"item_id": story, "source_id": f"source-{story}"})
    page = paper.pages[0].model_copy(
        update={
            "primitives": [
                p.model_copy(update={"item_id": story}) for p in paper.pages[0].primitives
            ]
        }
    )
    record = SimpleNamespace(**{**vars(paper.printed_bodies[STORY]), "item_id": story})
    paper = paper.model_copy(update={"pages": [page], "printed_bodies": {story: record}})
    return paper, item


def _close(paper, item, style=STYLE):
    return page_end.fill_last_page(paper, edit(edition(item)), style, {item.item_id: item}, CUTS)


@pytest.mark.parametrize("story", [STORY, "another-desk-story"])
def test_a_vacant_column_offers_the_reads_own_next_picture(story: str) -> None:
    """A deep left column must not hide a whole, empty right column from the picture offer."""
    paper, item = _case(story)
    result = _close(paper, item)
    page = result.pages[0]
    pictures = [p for p in page.primitives if p.type == "picture"]
    assert len(pictures) == 1
    assert pictures[0].x_px >= 414
    assert pictures[0].y_px + pictures[0].h_px <= FOOT
    picture_index = page.primitives.index(pictures[0])
    assert any(ref.page_n == page.n and ref.index == picture_index for ref in result.reading_order)
    assert all(not _overlaps(pictures[0], p) for p in page.primitives if p.role == "body")
    assert any(
        r.code == "page_end.own_picture" and r.params["slot"] == "side_column"
        for r in result.findings
    )


def test_an_occupied_column_never_takes_the_picture() -> None:
    paper, item = _case()
    occupied = _line(x_px=414, y_px=300, w_px=306, h_px=27, group="body:other")
    page = paper.pages[0]
    page = page.model_copy(update={"primitives": [*page.primitives, occupied]})
    result = _close(paper.model_copy(update={"pages": [page]}), item)
    assert not any(p.type == "picture" for p in result.pages[0].primitives)


def test_the_style_empty_floor_controls_the_side_offer() -> None:
    paper, item = _case()
    shapes = {
        key: value.model_copy(update={"empty_floor": 0.5})
        for key, value in STYLE.pages.shapes.items()
    }
    pages = STYLE.pages.model_copy(update={"shapes": shapes})
    restrictive = STYLE.model_copy(update={"pages": pages})
    assert any(p.type == "picture" for p in _close(paper, item).pages[0].primitives)
    assert not any(
        p.type == "picture" for p in _close(paper, item, restrictive).pages[0].primitives
    )


def test_the_same_picture_is_not_repeated() -> None:
    paper, item = _case()
    picture = next(p for p in _close(paper, item).pages[0].primitives if p.type == "picture")
    prior = picture.model_copy(update={"x_px": 74, "y_px": 107})
    page = paper.pages[0]
    page = page.model_copy(update={"primitives": [*page.primitives, prior]})
    result = _close(paper.model_copy(update={"pages": [page]}), item)
    assert sum(p.type == "picture" for p in result.pages[0].primitives) == 1


def test_a_picture_is_not_repeated_when_its_url_only_changes_query() -> None:
    paper, item = _case()
    picture = next(p for p in _close(paper, item).pages[0].primitives if p.type == "picture")
    assert picture.src is not None
    prior = picture.model_copy(update={"x_px": 74, "y_px": 107, "src": picture.src + "?w=640"})
    page = paper.pages[0].model_copy(update={"primitives": [*paper.pages[0].primitives, prior]})
    result = _close(paper.model_copy(update={"pages": [page]}), item)
    assert sum(p.type == "picture" for p in result.pages[0].primitives) == 1


def test_a_deliberate_air_page_rejects_page_end_picture_fill() -> None:
    paper, item = _case()
    page = paper.pages[0].model_copy(update={"air": True})
    result = _close(paper.model_copy(update={"pages": [page]}), item)
    assert not any(part.type == "picture" for part in result.pages[0].primitives)
    assert not any(reason.code == "page_end.own_picture" for reason in result.findings)


def _with_spares(item, count: int = 4):
    """The case's plan, plus a More pool that can state a band."""
    from app.curated.contracts.facts import BodyBlock
    from tests.test_curated_editor import facts

    clean = (
        "The pier is rebuilt. "
        "The fleet came home to a quay that no longer leaked, and the town counted its boats."
    )
    spares = [
        facts(f"m{index}", minutes=2, words=200, ways=2, source=f"m{index}").model_copy(
            update={
                "body": (BodyBlock(kind="paragraph", text=clean, words=len(clean.split())),),
                "brief": clean,
            }
        )
        for index in range(count)
    ]
    pool = {one.item_id: one for one in [item, *spares]}
    return edit(edition(item, *spares)), pool


def test_the_room_a_side_picture_leaves_is_asked_again() -> None:
    """GAP-78: the column under a side picture takes a band at the column's own width."""
    paper, item = _case()
    plan, pool = _with_spares(item)
    result = page_end.fill_last_page(paper, plan, STYLE, pool, CUTS)
    page = result.pages[0]
    picture = next(p for p in page.primitives if p.type == "picture")
    band = [p for p in page.primitives if (p.group_id or "").startswith(("preview:band:", "band"))]
    assert band, "the column under the picture prints a band"
    assert all(
        p.x_px >= picture.x_px and p.x_px + p.w_px <= picture.x_px + picture.w_px + 1 for p in band
    )
    assert all(p.y_px >= picture.y_px + picture.h_px for p in band), "never over the picture"
    assert all(p.y_px + p.h_px <= FOOT for p in band)
