"""An exhibit must fit its offered page, rather than strand part on another page."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.curated.flow import section_exhibits
from app.curated.flow.section_types import Section
from app.curated.styles import load_style


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_oversized_suite_is_left_to_the_desks_existing_sections(monkeypatch, frame_id: str) -> None:
    desk = SimpleNamespace(desk_id="desk", format="briefing", item_ids=["a", "b", "c"])
    original = Section(name="briefing", section_id="briefing", items=(), desk_id="desk")
    state = SimpleNamespace(
        plan=SimpleNamespace(desks=[desk], ledger=None, order=[], features=[], pairings=[]),
        sections=[original],
        style=load_style(),
        frame_id=frame_id,
        frame_width=646 if frame_id == "a4" else 350,
        facts={},
        cuts={},
        drawn=set(),
        paired=set(),
    )
    exhibit = SimpleNamespace(item_ids=("a", "b", "c"))
    monkeypatch.setattr(section_exhibits, "format_spec", lambda *_: SimpleNamespace(group_by=None))
    monkeypatch.setattr(section_exhibits, "suite_exhibit", lambda *_: exhibit)
    monkeypatch.setattr(section_exhibits, "suite_head", lambda *_args, **_kwargs: [object()])
    monkeypatch.setattr(section_exhibits, "height_of", lambda parts: 901 if parts else 0)
    monkeypatch.setattr(section_exhibits, "_page_room", lambda _: 900)
    monkeypatch.setattr(
        section_exhibits, "record_drawn", lambda *_: pytest.fail("oversized exhibit was staged")
    )
    section_exhibits.stage_exhibits(cast(Any, state))
    assert original in state.sections
    reasons = [section.finding for section in state.sections if section.finding]
    assert len(reasons) == 1 and reasons[0].code == "layout.exhibit_does_not_fit"
