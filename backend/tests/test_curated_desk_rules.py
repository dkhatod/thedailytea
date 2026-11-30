"""Desk membership follows stated choices, then facts, with an auditable reason."""

import pytest

from app.curated.contracts.body_cut import HOUSE_RULE
from app.curated.editor.desks import desk_for
from app.curated.styles import load_style
from tests.test_curated_editor import facts


# `medium_max_minutes` is inclusive: a 15-minute article is a medium, a 16-minute one is long.
@pytest.mark.parametrize(
    ("kind", "minutes", "expected", "code"),
    [
        ("video", 5, "watching", "desk.kind"),
        ("episode", 5, "watching", "desk.kind"),
        ("event", 5, "local", "desk.kind"),
        ("article", 16, "long_reads", "desk.length"),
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


def test_stated_desk_wins_and_unknown_falls_back() -> None:
    item = facts(kind="video")
    assert desk_for(item, {"src1": "news"}, HOUSE_RULE, load_style())[0] == "news"
    assert desk_for(item, {"src1": "news"}, HOUSE_RULE, load_style())[1].code == "desk.stated"
    desk, reason = desk_for(item, {"src1": "unknown"}, HOUSE_RULE, load_style())
    assert desk == "watching"
    assert reason.code == "desk.fallback"
    assert reason.params["stated"] == "unknown"
