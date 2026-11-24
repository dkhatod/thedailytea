"""Every minute the paper prints is a quarter glyph, never a decimal (ADR a10 §1).

The consumer is the composed page plan: the test reads the primitives, not the ledger
that was supposed to produce them. Material is synthetic (no corpus text).
"""

from __future__ import annotations

import re

from app.curated.contracts.editorial import format_minutes, spelled_extent, spelled_minutes
from app.curated.critic import check
from app.curated.critic.rules.base import Context
from app.curated.critic.rules.minute import decimal_minute, spelled_minute
from app.curated.editor import make_plan
from app.curated.flow.furniture.words import sitting_words
from app.curated.flow.keyed import Keyed
from app.curated.styles import load_style
from app.services.curated_compose import compose_plans
from tests.curated_editor_fixtures import edition, facts
from tests.test_curated_critic_fixture import page as page_of
from tests.test_curated_critic_fixture import text

DECIMAL = re.compile(r"(?<![\d.])\d+\.\d+\s*min\b", re.I)
STYLE = load_style()


def _day():
    """A fixture day whose printed cost is a quarter-minute, not a whole one."""
    lead = facts("min-i1", minutes=12, words=300, source="min-src")
    brief = facts("min-i2", minutes=2, words=120, source="min-src")
    editorial = make_plan(edition(lead, brief, source_desks={"min-src": "news"}))
    pool = {item.item_id: item for item in (lead, brief)}
    composed = compose_plans(style=STYLE, editorial=editorial, facts=pool)
    return editorial, pool, composed.page_plans["a4"]


def _printed(plan) -> list[str]:
    return [
        line.text
        for page in plan.pages
        for primitive in page.primitives
        for line in primitive.lines
    ]


def test_one_formatter_prints_the_four_quarter_glyphs_and_no_decimal() -> None:
    assert format_minutes(29.25) == "29¼"
    assert format_minutes(4.5) == "4½"
    assert format_minutes(0.75) == "¾"
    assert format_minutes(12) == "12"
    assert format_minutes(0.2) == ""
    assert format_minutes(0) == ""
    assert spelled_minutes(29.75) == "thirty minutes"
    assert spelled_minutes(1) == "one minute"
    # The masthead shares the footer's quarter: 11.75 is never rounded up to 12 (Judge1 a).
    assert spelled_extent(11.75) == "eleven and three-quarters minutes"
    assert spelled_extent(30) == "thirty minutes"


def test_the_composed_day_prints_no_decimal_minute() -> None:
    _, _, plan = _day()
    printed = _printed(plan)
    offenders = [line for line in printed if DECIMAL.search(line)]
    assert not offenders, offenders
    assert any("¼" in line or "½" in line or "¾" in line for line in printed), printed


def test_the_critic_refuses_a_decimal_minute_and_accepts_a_fraction() -> None:
    editorial, pool, plan = _day()
    primitive = text(0, 0, 306, words="29.25 min read")
    bad = plan.model_copy(update={"pages": [page_of(1, [primitive], role="body"), *plan.pages[1:]]})
    findings = decimal_minute(Context.of(bad, editorial, pool, STYLE))
    assert [(row.code, row.params) for row in findings] == [
        ("minute.decimal", {"printed": "29.25"})
    ]
    good = plan.model_copy(
        update={
            "pages": [
                page_of(
                    1,
                    [text(0, 0, 306, words="29¼ min read")],
                    role="body",
                ),
                *plan.pages[1:],
            ]
        }
    )
    assert decimal_minute(Context.of(good, editorial, pool, STYLE)) == []


def test_the_masthead_spells_the_reading_minutes_and_carries_the_ledger_key() -> None:
    editorial, _, plan = _day()
    read = plan.ledger.number("edition.read") if plan.ledger else None
    assert read is not None
    words = sitting_words(editorial.model_copy(update={"ledger": plan.ledger}))
    assert isinstance(words, Keyed)
    # Cause of the re-pin: spelled_extent, not the whole-minute round (Judge1 a).
    assert str(words) == f"{spelled_extent(read.value).capitalize()} for Dhruv"
    assert words.numbers == (read,)
    cover = next(page for page in plan.pages if page.role == "cover")
    # Cover3: a spelled extent that wraps falls back to the numeral form. Both forms
    # carry `edition.read`; only the one-line form reaches the page.
    numeral = format_minutes(read.value)
    masthead = [
        primitive
        for primitive in cover.primitives
        if any(
            re.search(r"minutes? for", line.text, re.I) or numeral.lower() in line.text.lower()
            for line in primitive.lines
        )
    ]
    assert masthead
    assert any(number.key == "edition.read" for number in masthead[0].numbers)
    assert not any(number.key == "edition.sitting" for number in masthead[0].numbers)
    findings = check(plan, editorial, {}, STYLE)
    assert not any(row.rule == "minute" for row in findings), [row.code for row in findings]


def test_the_masthead_says_today_when_the_account_has_no_name() -> None:
    editorial, _, plan = _day()
    inputs = editorial.inputs.model_copy(update={"reader_name": " "})
    nameless = editorial.model_copy(update={"inputs": inputs, "ledger": plan.ledger})
    assert str(sitting_words(nameless)).endswith(" today")


def test_a_hand_broken_spelled_minute_is_refused_against_the_ledger() -> None:
    editorial, _, plan = _day()
    read = plan.ledger.number("edition.read") if plan.ledger else None
    assert read is not None
    cover = next(page for page in plan.pages if page.role == "cover")
    primitive = next(
        primitive
        for primitive in cover.primitives
        if any(number.key == "edition.read" for number in primitive.numbers)
    )
    # A hand-broken spelling must still be refused: the critic reads the page, not the
    # word builder. Cover3's numeral fallback means the fixture prints `1¼ min`, so the
    # falsifier writes a wrong spelled form onto that primitive itself.
    wrong = f"{spelled_extent(read.value + 1).capitalize()} for Dhruv"
    broken_lines = [
        one.model_copy(update={"text": wrong if index == 0 else ""})
        for index, one in enumerate(primitive.lines)
    ]
    broken_primitive = primitive.model_copy(update={"lines": broken_lines})
    pages = [*plan.pages]
    pages[pages.index(cover)] = cover.model_copy(
        update={"primitives": [broken_primitive if p is primitive else p for p in cover.primitives]}
    )
    bad = plan.model_copy(update={"pages": pages})
    rows = spelled_minute(Context.of(bad, editorial, {}, STYLE))
    assert [row.code for row in rows] == ["minute.spelled_disagrees"]


def test_a_minute_under_one_is_never_called_a_half_of_a_minute() -> None:
    """Owner ruling 23 Nov: a sub-minute cover says UNDER A MINUTE, not a fraction phrase."""
    assert spelled_extent(0.1).lower() == "under a minute"
    assert spelled_extent(0.5).lower() == "under a minute"
    assert spelled_extent(0.75).lower() == "under a minute"
    # Fractions of a whole minute keep the footer's quarter (Judge1 a).
    assert spelled_extent(11.75) == "eleven and three-quarters minutes"
