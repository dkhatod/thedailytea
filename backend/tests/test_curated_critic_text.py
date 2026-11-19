"""The text rules, one at a time: a plan that must fail and one that must pass.

What the words say: nothing under the style's floor, no stray value or raw markup, no name
twice, a heading that keeps the lines after it, and a cover that prints the lead as the lead
and not again in its list.
"""

from __future__ import annotations

from tests.test_curated_critic_fixture import (
    BOTTOM,
    LEFT,
    STYLE,
    TOP,
    page,
    plenty,
    text,
    world_of,
)


def test_type_reports_text_under_the_floor() -> None:
    """Nothing a reader reads is smaller than the style's floor (page kit §9)."""
    bad = world_of([page(1, [text(LEFT, TOP, size=STYLE.tokens.floor_px - 1)]), plenty(2)])
    assert bad.codes("type") == ["type.below_floor"]
    good = world_of([page(1, [text(LEFT, TOP, size=STYLE.tokens.floor_px)]), plenty(2)])
    assert good.codes("type") == []


def test_junk_reports_a_stray_value_printed_as_text() -> None:
    """`undefined` on a page is a builder's mistake, not a word."""
    bad = world_of([page(1, [text(LEFT, TOP, words="undefined")]), plenty(2)])
    assert bad.codes("junk") == ["junk.stray_value"]
    good = world_of([page(1, [text(LEFT, TOP, words="a plain sentence")]), plenty(2)])
    assert good.codes("junk") == []


def test_a_code_sample_s_placeholder_is_not_junk() -> None:
    """A code block's `<extension UUID>` is the source's own sample, not leaked markup."""
    sample = "moz-extension://<extension UUID>/web_accessible_resources/adsbygoogle.js"
    code = text(LEFT, TOP, words=sample, kind="code")
    assert world_of([page(1, [code]), plenty(2)]).codes("junk") == []
    prose = text(LEFT, TOP, words=sample)
    assert world_of([page(1, [prose]), plenty(2)]).codes("junk") == ["junk.stray_value"]


def test_dup_reports_a_name_printed_twice() -> None:
    """Page kit §9: a name printed twice in a row reads as a fault."""
    bad = world_of([page(1, [text(LEFT, TOP, words="Paris, Paris")]), plenty(2)])
    assert bad.codes("dup") == ["dup.repeat"]
    good = world_of([page(1, [text(LEFT, TOP, words="Paris and France")]), plenty(2)])
    assert good.codes("dup") == []


def test_orphan_reports_a_heading_at_the_foot_of_its_column() -> None:
    """Page kit §7.3: a heading keeps the lines after it."""
    head = text(LEFT, BOTTOM - 24, role="heading", w=306)
    bad = world_of([page(1, [*plenty(1).primitives[:37], head]), plenty(2)])
    assert bad.codes("orphan") == ["orphan.heading"]
    kept = [
        *plenty(1).primitives[:36],
        text(LEFT, BOTTOM - 48, role="heading", w=306),
        text(LEFT, BOTTOM - 24, w=306),
    ]
    assert world_of([page(1, kept), plenty(2)]).codes("orphan") == []


def test_leadrepeat_reports_the_lead_in_the_cover_s_list() -> None:
    """Page kit §5: the lead appears once on the cover, never again in the list."""
    cover = page(
        1,
        [text(LEFT, TOP, item_id="a1", group_id="cover:lead")],
        role="cover",
        air=True,
        refs={"a1": 2},
    )
    assert world_of([cover, plenty(2)]).codes("leadrepeat") == ["leadrepeat.listed"]
    fine = page(
        1,
        [text(LEFT, TOP, item_id="a1", group_id="cover:lead")],
        role="cover",
        air=True,
        refs={"r1": 2},
    )
    assert world_of([fine, plenty(2)]).codes("leadrepeat") == []


def test_leadrepeat_reports_a_cover_that_does_not_mark_the_lead() -> None:
    """The cover names the lead as the lead, not as one of the others."""
    cover = page(1, [text(LEFT, TOP, words="The lead")], role="cover", air=True)
    assert world_of([cover, plenty(2)]).codes("leadrepeat") == ["leadrepeat.not_marked"]
