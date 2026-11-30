"""A desk line counts and times what the section actually prints."""

from __future__ import annotations

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.flow.book import cuts_for
from app.curated.flow.desk_more_count import restated_details
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import LEFT, TOP, page, plenty, text, world_of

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
            text(LEFT, TOP + 30, role="title", words="A story", item_id="a",
                 group_id="rundown:desk:news:a"),
            text(LEFT, TOP + 60, role="title", words="B story", item_id="b",
                 group_id="preview:news-story"),
        ],
        section="exhibit",
    )
    out = restated_details([first, plenty(4)], STYLE, ledger, cuts_for(STYLE))
    words = " ".join(line.text for line in out[0].primitives[0].lines)
    assert "2 stories" in words
    assert "10 min" in words
    assert "17 in More" in words
