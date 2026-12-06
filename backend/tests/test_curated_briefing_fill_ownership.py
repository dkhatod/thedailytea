"""A briefing's optional fill can only offer that desk's own material."""

from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.curated.flow import section_exhibits
from app.curated.flow.section_types import Section
from app.curated.styles import load_style


@pytest.mark.parametrize("desk_id", ["news", "another-briefing"])
def test_briefing_fill_never_takes_another_desks_items(monkeypatch, desk_id: str) -> None:
    section = Section(name="briefing", section_id="briefing", items=(), desk_id=desk_id)
    state = SimpleNamespace(
        style=load_style(),
        frame_id="a4",
        sections=[section],
        plan=SimpleNamespace(pairings=[], features=[]),
        facts={"foreign": object(), "owned": object()},
        cuts={},
        frame_width=646,
        type_scale=None,
    )
    desk = SimpleNamespace(desk_id=desk_id, format="briefing", item_ids=["owned"])
    seen: list[list[str]] = []
    monkeypatch.setattr(section_exhibits, "_pool", lambda _: ["foreign", "owned"])
    monkeypatch.setattr(section_exhibits, "_page_room", lambda _: 900)
    monkeypatch.setattr(section_exhibits, "record_drawn", lambda *_: None)
    monkeypatch.setattr(section_exhibits, "_without", lambda section, _: section)

    def grid(_style, _cuts, _facts, candidates, _widths, **_kwargs):
        seen.append(list(candidates))
        return SimpleNamespace(height_px=100, parts=[])

    monkeypatch.setattr(section_exhibits, "preview_grid", grid)
    section_exhibits._fill_short_briefing(cast(Any, state), cast(Any, desk), set())
    assert seen == [["owned"]]


def test_briefing_does_not_create_a_grid_from_foreign_items(monkeypatch) -> None:
    state = SimpleNamespace(
        style=load_style(),
        frame_id="a4",
        sections=[Section(name="briefing", section_id="briefing", items=(), desk_id="news")],
        plan=SimpleNamespace(pairings=[], features=[]),
        facts={"foreign": object()},
        cuts={},
        frame_width=646,
        type_scale=None,
    )
    desk = SimpleNamespace(desk_id="news", format="briefing", item_ids=[])
    monkeypatch.setattr(section_exhibits, "_pool", lambda _: ["foreign"])
    monkeypatch.setattr(
        section_exhibits, "preview_grid", lambda *_args, **_kwargs: pytest.fail("foreign grid")
    )
    section_exhibits._fill_short_briefing(cast(Any, state), cast(Any, desk), set())
