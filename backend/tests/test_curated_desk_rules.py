"""Desk membership follows stated choices, then facts, with an auditable reason."""

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for
from app.curated.styles import load_style
from tests.test_curated_editor import facts


# `medium_max_minutes` is inclusive: a 15-minute article is a medium, a 16-minute one is long —
# but only in a paper whose reader asked for the Long reads desk (ruling D131: it is opt-in).
@pytest.mark.parametrize(
    ("kind", "minutes", "expected", "code"),
    [
        ("video", 5, "youtube", "desk.kind"),
        ("episode", 5, "watching", "desk.claim"),
        ("event", 5, "local", "desk.kind"),
        ("article", 16, "news", "desk.kind"),
        ("article", 55, "news", "desk.kind"),
        ("article", 15, "news", "desk.kind"),
        ("article", 14, "news", "desk.kind"),
        ("podcast", 5, "listening", "desk.kind"),
        ("album", 5, "listening", "desk.kind"),
        ("track", 5, "listening", "desk.kind"),
    ],
)
def test_fact_rules(kind: str, minutes: int, expected: str, code: str) -> None:
    item = facts(
        kind=kind,
        minutes=minutes,
        series="Series" if kind == "episode" else None,
        series_id="series" if kind == "episode" else None,
        episode=1 if kind == "episode" else None,
    )
    desk, reason = desk_for(item, {}, HOUSE_RULE, load_style())
    assert desk == expected
    assert reason.code == code


def test_an_opt_in_desk_claims_nothing_until_the_reader_opens_it() -> None:
    """A 16-minute article is a long read only in a paper that asked for Long reads."""
    item = facts(kind="article", minutes=16)
    style = load_style()
    assert desk_for(item, {}, HOUSE_RULE, style)[0] == "news"
    desk, reason = desk_for(item, {}, HOUSE_RULE, style, rooms={"long_reads": "usual"})
    assert (desk, reason.code) == ("long_reads", "desk.length")


def test_source_platform_claim_is_data_and_explicit_assignment_wins() -> None:
    """A source platform claims its material unless the reader chooses another desk."""
    item = facts(kind="article").model_copy(update={"source_plugin": "substack"})
    style = load_style()
    desk, reason = desk_for(item, {}, HOUSE_RULE, style)
    assert desk == "substack"
    assert reason.params["desk"] == "substack"
    assert desk_for(item, {item.source_id: "news"}, HOUSE_RULE, style)[0] == "news"
    assert (
        desk_for(item.model_copy(update={"source_plugin": "another"}), {}, HOUSE_RULE, style)[0]
        == "news"
    )


def test_second_platform_can_claim_another_section_with_style_data_only() -> None:
    style = load_style()
    template = next(row for row in style.desks if row.id == "substack")
    claim = template.claim[0].model_copy(update={"value": "another_platform"})
    other = template.model_copy(update={"id": "other_publications", "claim": (claim,)})
    style = style.model_copy(
        update={"desks": tuple(other if row.id == "substack" else row for row in style.desks)}
    )
    item = facts(kind="article").model_copy(update={"source_plugin": "another_platform"})
    assert desk_for(item, {}, HOUSE_RULE, style)[0] == "other_publications"


def test_a_stated_opt_in_desk_is_not_opened_by_the_source_mapping() -> None:
    """A source routed to a closed desk falls through, exactly like an unknown desk."""
    item = facts(kind="article", minutes=16)
    desk, reason = desk_for(item, {"src1": "long_reads"}, HOUSE_RULE, load_style())
    assert (desk, reason.code) == ("news", "desk.fallback")
    assert reason.params["stated"] == "long_reads"


def test_stated_desk_wins_and_unknown_falls_back() -> None:
    item = facts(kind="video")
    assert desk_for(item, {"src1": "news"}, HOUSE_RULE, load_style())[0] == "news"
    assert desk_for(item, {"src1": "news"}, HOUSE_RULE, load_style())[1].code == "desk.stated"
    desk, reason = desk_for(item, {"src1": "unknown"}, HOUSE_RULE, load_style())
    assert desk == "youtube"
    assert reason.code == "desk.fallback"
    assert reason.params["stated"] == "unknown"
