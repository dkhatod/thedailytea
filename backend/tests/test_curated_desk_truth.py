"""A desk line counts and times what the section actually prints."""

from __future__ import annotations

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.flow.book import cuts_for
from app.curated.flow.desk_more_count import restated_details
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import LEFT, TOP, page, plenty, text

STYLE = load_style()


def _number(key: str, value: float) -> LedgerNumber:
    return LedgerNumber(key=key, value=value, unit="items", sitting_minutes=60)


def test_a_desk_line_restates_the_printed_count_and_minutes() -> None:
    numbers = [
        _number("desk.news.held", 26),
        _number("desk.news.printed", 0.75),
        _number("desk.news.left", 17),
        _number("more.desk.news", 17),
        _number("item.a.printed", 4),
        _number("item.b.printed", 6),
    ]
    ledger = Ledger(numbers={one.key: one for one in numbers})
    detail = text(
        LEFT,
        TOP,
        role="label",
        words="26 stories · ¾ min",
        numbers=tuple(numbers[:3]),
    )
    first = page(
        3,
        [
            detail,
            text(
                LEFT,
                TOP + 30,
                role="title",
                words="A story",
                item_id="a",
                group_id="rundown:desk:news:a",
            ),
            text(
                LEFT,
                TOP + 60,
                role="title",
                words="B story",
                item_id="b",
                group_id="preview:news-story",
            ),
        ],
        section="exhibit",
    )
    out = restated_details([first, plenty(4)], STYLE, ledger, cuts_for(STYLE))
    words = " ".join(line.text for line in out[0].primitives[0].lines)
    assert "2 stories" in words
    assert "10 min" in words
    assert "17 in More" in words


def test_no_section_is_only_a_desk_header() -> None:
    """A desk with no stories in its section leaves no head to leak onto a neighbouring page."""
    from pathlib import Path

    from app.curated.dev import review
    from app.curated.flow import cuts_for
    from app.curated.flow.sections import build

    corpus = Path(__file__).resolve().parents[2] / "harness-local/corpus"
    if not (corpus / "real/heavy-2026-11-14.json").is_file():
        return  # corpus-less CI: the rule above is the oracle, this is the real-day proof
    day = review.one_day_edition("heavy-2026-11-14", directory=corpus / "real", desks=True)
    style = load_style()
    frame = next(one for one in style.frames if one.frame_id == "a4")
    built = build(
        style,
        day.plan,
        {item.item_id: item for item in day.pool},
        cuts_for(style),
        frame_width=frame.content_px,
        column_width=frame.columns_px[0],
        gutter_px=frame.gutter_px,
    )
    headless_only = [
        section
        for section in built
        if not section.items
        and section.pages is None
        and not any(part.item_id for part in section.head)
    ]
    assert headless_only == []


def test_a_display_page_deck_uses_the_deck_role() -> None:
    """A deck is one size, not a second bold headline competing with the title."""
    from app.curated.contracts.block_language import Primitive

    block = load_style().blocks["display-piece"]

    def leaves(primitives) -> list[Primitive]:
        out: list[Primitive] = []
        for primitive in primitives:
            if primitive.children:
                out.extend(leaves(primitive.children))
            else:
                out.append(primitive)
        return out

    parts = leaves(block.primitives)
    assert not any(part.style == "statement" for part in parts)
    assert any(part.style == "deck" for part in parts)


def test_a_brief_row_does_not_draw_a_short_rule() -> None:
    """A rule at a desk cell's own width is a stub at the foot of a short page."""

    def has_rule(primitive) -> bool:
        return primitive.type == "rule" or any(has_rule(child) for child in primitive.children)

    for name in ("brief-row", "close-row"):
        block = load_style().blocks[name]
        assert not any(has_rule(primitive) for primitive in block.primitives), name


def test_a_breather_plate_carries_its_storys_headline() -> None:
    """An interstitial picture never prints alone: its own story names it."""
    block = load_style().blocks["breather-plate"]

    def leaves(primitives):
        out = []
        for primitive in primitives:
            if primitive.children:
                out.extend(leaves(primitive.children))
            else:
                out.append(primitive)
        return out

    parts = leaves(block.primitives)
    assert any(part.style == "band-title" and part.text == "{item.title}" for part in parts)


def test_an_end_panel_does_not_land_before_more() -> None:
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root / "scripts/edition_reel"))
    if not (root / "harness-local/corpus/nightly/day-2026-11-30.json").is_file():
        return
    from compose_days import compose_one

    result = compose_one(
        "day-2026-11-30",
        corpus_dir=root / "harness-local/corpus/nightly",
        measured_dir=root / "harness-local/corpus/measured",
    )
    plan = next(f for f in result["bundle"]["frames"] if f["frame"]["frame_id"] == "a4")["plan"]
    more_at = next((p["n"] for p in plan["pages"] if p["section"] == "more"), 10_000)
    orphan_end = [p["n"] for p in plan["pages"] if p["section"] == "end" and p["n"] < more_at]
    assert orphan_end == []
