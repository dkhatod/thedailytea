"""Desk labels versus detail lines when restatement meets stamped numbers."""

from __future__ import annotations

import pytest

from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.flow.book import cuts_for
from app.curated.flow.desk_more_count import restated_details
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import LEFT, TOP, page, plenty, text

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
