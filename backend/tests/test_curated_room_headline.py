"""Room text boxes and row headlines: one line-box owner and whole-word titles."""

from __future__ import annotations

from app.curated.flow import book, cuts_for
from app.curated.styles import load_style
from tests.curated_editor_fixtures import edit, edition, facts
from tests.test_curated_room import _paper, _room_pages, _story


def test_room_text_boxes_use_the_one_line_box_owner_and_cover_their_lines() -> None:
    """F-004/room: declared boxes and drawn lines share line_px_for on both frames."""
    from app.curated.flow.form_primitives import line_px_for

    style = load_style()
    for frame_id in ("a4", "phone"):
        paper = _paper(style, [8, 5, 3, 2], frame_id=frame_id)
        pages = _room_pages(paper)
        assert pages, frame_id
        checked = 0
        for page in pages:
            for pr in page.primitives:
                gid = str(pr.group_id or "")
                if pr.type != "text" or not gid.startswith("room:") or gid.endswith(":ground"):
                    continue
                lines = pr.lines or []
                if not lines:
                    continue
                assert abs(pr.line_px - line_px_for(pr.role, pr.size_px)) < 0.6, (
                    frame_id,
                    page.n,
                    pr.role,
                    pr.size_px,
                    pr.line_px,
                )
                if pr.role in ("title", "heading", "deck", "note"):
                    assert pr.h_px + 0.5 >= round(pr.line_px * len(lines)), (
                        frame_id,
                        page.n,
                        pr.role,
                        pr.h_px,
                        pr.line_px,
                        len(lines),
                    )
                checked += 1
        assert checked > 0, frame_id


def test_a_room_row_headline_prints_whole_and_never_breaks_a_word() -> None:
    """Blind F-002/F-003: rows print the full title and never split a word mid-token."""
    import re

    long_titles = (
        "On this day in space! Dec. 29, 1777: Captain James Cook observes an annular solar "
        "eclipse while searching for the Northwest Passage",
        "SpaceX Seeks FCC Approval for 605-Satellite Lunar Communications Network",
    )
    style = load_style()
    pool = [
        _story(0, 8),
        _story(1, 5).model_copy(update={"title": long_titles[0]}),
        _story(2, 4).model_copy(update={"title": long_titles[1]}),
        _story(3, 1),
    ]
    lead = facts("lead", minutes=8, words=1600, source="src1", title="The pier reopens")
    plan = edit(edition(lead, *pool, source_desks={"src1": "news", "wire": "world"}), style=style)
    paper = book.compose(
        style=style,
        plan=plan,
        facts={one.item_id: one for one in (lead, *pool)},
        cuts=cuts_for(style),
        frame_id="phone",
    )
    pages = _room_pages(paper)
    assert pages
    seen: set[str] = set()
    for page in pages:
        for pr in page.primitives:
            if pr.type != "text" or str(pr.group_id or "") != "room:item":
                continue
            if pr.item_id not in {one.item_id for one in pool}:
                continue
            if pr.role not in ("heading", "title"):
                continue
            item = next(one for one in pool if one.item_id == pr.item_id)
            printed = " ".join(line.text for line in pr.lines)

            def norm(text: str) -> str:
                return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()

            assert norm(printed) == norm(item.title), (item.title, [line.text for line in pr.lines])
            seen.add(item.item_id)
    assert {pool[1].item_id, pool[2].item_id} <= seen
