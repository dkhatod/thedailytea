"""Desk labels versus detail lines when restatement meets stamped numbers."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.flow.book import cuts_for
from app.curated.flow.desk_more_count import restated_details
from app.curated.styles import load_style
from tests.curated_critic_fixture import LEFT, TOP, page, plenty, text

STYLE = load_style()


def _number(key: str, value: float) -> LedgerNumber:
    return LedgerNumber(key=key, value=value, unit="items", sitting_minutes=60)


def test_a_phone_desk_label_is_not_restated_into_a_duplicate_primitive() -> None:
    numbers = [
        _number("desk.news.held", 32),
        _number("desk.news.printed", 0.75),
        _number("desk.news.left", 87),
        _number("more.desk.news", 87),
        _number("item.a.printed", 4),
    ]
    ledger = Ledger(numbers={one.key: one for one in numbers})
    label = text(
        LEFT,
        TOP,
        role="label",
        words="News",
        group_id="desk:news",
        numbers=tuple(numbers[:3]),
    )
    story = text(
        LEFT,
        TOP + 30,
        role="title",
        words="A story",
        item_id="a",
        group_id="rundown:desk:news:a",
    )
    first = page(3, [label, story], section="lead")
    out = restated_details([first, plenty(4)], STYLE, ledger, cuts_for(STYLE))
    labels = [
        part
        for part in out[0].primitives
        if (part.group_id or "") == "desk:news" and part.type == "text"
    ]
    assert len(labels) == 1
    assert " ".join(line.text for line in labels[0].lines) == "News"


def test_a_contents_desk_line_counts_the_desk_items_its_pages_print() -> None:
    """issue-04: the contents' "to watch" agrees with the desk pages, not the cover lead."""
    held = LedgerNumber(
        key="desk.youtube.held",
        value=3,
        unit="items",
        sitting_minutes=60,
        item_ids=("09d", "08a2", "a4f77"),
    )
    left = LedgerNumber(
        key="desk.youtube.left", value=65, unit="items", sitting_minutes=60, item_ids=("a",)
    )
    more = LedgerNumber(
        key="more.desk.youtube", value=65, unit="items", sitting_minutes=60, item_ids=("a",)
    )
    ledger = Ledger(numbers={one.key: one for one in (held, left, more)})
    contents = text(
        LEFT,
        TOP,
        role="label",
        words="Watch Channels · 3 to watch",
        group_id="contents:list",
        numbers=(held,),
    )
    feature = text(
        LEFT,
        TOP,
        role="title",
        words="A Piece Of Furniture You Can Live In",
        group_id="feature:09d",
        open_item_id="09d",
    )
    wall = text(
        LEFT,
        TOP,
        role="title",
        words="We are Giving Away Five Vitra Uten.Silo RE II Organisers",
        item_id="08a2",
        group_id="wall:08a2",
    )
    out = restated_details(
        [page(2, [contents]), page(10, [feature]), page(11, [wall])],
        STYLE,
        ledger,
        cuts_for(STYLE),
    )
    words = " ".join(line.text for line in out[0].primitives[0].lines)
    assert "2 to watch" in words, words
    assert "3 to watch" not in words


def test_a_detail_line_with_no_style_template_is_refused() -> None:
    numbers = [
        _number("desk.news.held", 26),
        _number("desk.news.printed", 0.75),
        _number("desk.news.left", 17),
        _number("more.desk.news", 17),
    ]
    ledger = Ledger(numbers={one.key: one for one in numbers})
    detail = text(
        LEFT,
        TOP,
        role="label",
        words="26 pieces · ¾ min",
        numbers=tuple(numbers[:3]),
    )
    first = page(3, [detail], section="exhibit")
    with pytest.raises(Exception, match="no desk detail template"):
        restated_details([first, plenty(4)], STYLE, ledger, cuts_for(STYLE))
