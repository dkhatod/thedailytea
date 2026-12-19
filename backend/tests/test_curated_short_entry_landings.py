"""A short entry prints the same considered sentence wherever it lands (owner, 23 Nov).

Facts owns the sentence and its reader-facing pointer (`ItemFacts.deck`); flow owns which
block prints a row. An also-list row and a rundown row must both show that sentence and never
an internal kind word. The paired item still leaves the rundown and prints exactly once.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import replace

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Feature, Pairing
from app.curated.contracts.facts import ItemFacts, Length
from app.curated.contracts.style import TypeScale
from app.curated.facts import build_facts
from app.curated.flow.book import cuts_for
from app.curated.flow.columns import Item
from app.curated.flow.pairing import pairing_items
from app.curated.styles import load_style
from tests.test_curated_short_entry import short_version

STYLE = load_style()
CUTS = cuts_for(STYLE)


def _normal(item_id: str = "normal-1") -> ItemFacts:
    original = short_version()
    version = replace(
        original,
        item_id=item_id,
        version_id=f"{item_id}-v1",
        title="A full council report",
        payload={
            **original.payload,
            "title": "A full council report",
            "body": [{"kind": "paragraph", "text": " ".join(["The council met again."] * 40)}],
        },
    )
    return build_facts(version)


def _lines(items: Sequence[Item]) -> list[str]:
    return [line.text for item in items for part in item.parts for line in part.lines]


def test_a_promotional_summary_does_not_become_the_short_entry() -> None:
    """The Verge/BBC specimen: a channel plug must not replace the surviving sentence."""
    original = short_version()
    version = replace(
        original,
        payload={
            **original.payload,
            "summary": "Subscribe to our channel here: https://bbc.in/bbcnews",
        },
    )
    facts = build_facts(version)
    deck = facts.deck or ""
    assert "Subscribe" not in deck
    assert "The mayor resigned on Tuesday." in deck
    assert "Read it at News." in deck


def test_a_short_entry_with_no_surviving_sentence_prints_no_word_none() -> None:
    original = short_version()
    version = replace(
        original,
        payload={
            **original.payload,
            "summary": "Subscribe to our channel here: https://bbc.in/bbcnews",
            "body": [{"kind": "paragraph", "text": "SportsExpand"}],
        },
    )
    facts = build_facts(version)
    assert facts.deck == "Read it at News."


def test_a_short_entry_in_an_also_list_prints_its_sentence_and_no_kind_word() -> None:
    """The consuming surface: the pairing's emitted parts, not a facts field."""
    short = build_facts(short_version()).model_copy(
        update={"length": Length(value=2, unit="watch", source="stated")}
    )
    normal = _normal()
    facts = {short.item_id: short, normal.item_id: normal}
    feature = Feature(
        item_id="feature-1",
        mode="full",
        weight=1,
        reasons=[Reason(kind="editor", code="t", params={})],
    )
    pairing = Pairing(
        feature_id=feature.item_id,
        heading_kind="creator",
        item_ids=[short.item_id, normal.item_id],
    )
    paired: set[str] = set()
    items = pairing_items(
        feature,
        style=STYLE,
        cuts=CUTS,
        pairings=[pairing],
        facts=facts,
        paired=paired,
        column_width=306,
        type_scale=TypeScale(),
    )
    words = _lines(items)
    assert short.title in words
    assert "The mayor resigned on Tuesday. Read it at News." in words
    assert "article" not in words
    assert "2 min to watch" not in words
    assert sum(one.startswith("Also from") for one in words) == 1
    assert paired == {short.item_id, normal.item_id}


def test_a_whole_article_keeps_the_pairing_row_it_has() -> None:
    """Control: the short-entry rule does not take an ordinary article's row."""
    normal = _normal()
    facts = {normal.item_id: normal, "feature-1": normal}
    feature = Feature(
        item_id="feature-1",
        mode="full",
        weight=1,
        reasons=[Reason(kind="editor", code="t", params={})],
    )
    pairing = Pairing(
        feature_id=feature.item_id,
        heading_kind="creator",
        item_ids=[normal.item_id],
    )
    items = pairing_items(
        feature,
        style=STYLE,
        cuts=CUTS,
        pairings=[pairing],
        facts=facts,
        paired=set(),
        column_width=306,
        type_scale=TypeScale(),
    )
    words = _lines(items)
    assert "article" not in words, "an internal kind word never prints"
    assert any("min read" in one for one in words)


def test_a_short_entry_in_the_rundown_prints_the_same_sentence() -> None:
    """The day with a short entry in its rundown; check the printed page, not the plan."""
    from app.curated.flow import compose
    from app.curated.probes.fixture_inputs import fixture_editions, fixture_facts

    pool = fixture_facts()
    short = build_facts(short_version())
    plan = fixture_editions()[0]
    item_id = next(item_id for group in plan.rundown for item_id in group.item_ids)
    landed = short.model_copy(
        update={
            "item_id": item_id,
            "length": Length(value=2, unit="watch", source="stated"),
        }
    )
    pool[item_id] = landed
    composed = compose(
        style=STYLE,
        plan=plan,
        facts=pool,
        cuts=CUTS,
        frame_id="a4",
    )
    words = [
        line.text
        for page in composed.pages
        for part in page.primitives
        for line in part.lines
        if part.item_id == item_id
    ]
    assert short.title in words
    assert any("The mayor resigned on Tuesday. Read it at News." in one for one in words)
    assert not any("min " in one for one in words)


def test_the_legacy_remainder_rows_stack_instead_of_overprinting() -> None:
    """Decision 29: the legacy paper retires after r11, but must not ship broken."""
    from app.curated.flow import compose
    from app.curated.probes.review import _real_days

    days = [day for day in _real_days() if day[0].startswith("live")]
    if not days:
        return  # the open corpus is private and absent; the two tests above still run
    _name, plan, pool = days[0]
    composed = compose(
        style=STYLE,
        plan=plan,
        facts={item.item_id: item for item in pool},
        cuts=CUTS,
        frame_id="a4",
    )
    rows = [
        part
        for page in composed.pages
        for part in page.primitives
        if (part.group_id or "").startswith("rundown:more:") and part.lines
    ]
    # Owner decision 59 (25 November 2026): a domain beats nothing, so the five groups whose
    # only name is a host print again (`theverge.com, 10 more` and its four companions).
    # AD Keep2 M1: three AniList feeds state one name, so their 16/14/14 rows share one
    # `AniList, 44 more` row: 19 -> 17. More6 had printed 6. The law this test states is the
    # stacking, not the count; the count is pinned so a dropped pointer is named.
    assert len(rows) == 17
    counts = Counter(part.y_px for part in rows)
    assert counts and counts.most_common(1)[0][1] <= 2, counts.most_common(4)
