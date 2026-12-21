"""Large page-end bands negotiate real space and the style's story limit."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.curated.flow import page_end_band, pages
from app.curated.flow.book import cuts_for
from tests.curated_editor_fixtures import edit, edition
from tests.test_curated_edition_shape import STYLE, _second_consumer, _with_spares
from tests.test_curated_page_end import CUTS, _closing_paper, _line


def _offer(frame_id: str, *, shape=None, ids=None):
    _, facts = _with_spares(STYLE, spares=12)
    return page_end_band.choose_band(
        STYLE,
        shape or STYLE.pages.shape("long"),
        frame_id,
        cuts_for(STYLE),
        facts,
        ids if ids is not None else [f"m{i}" for i in range(12)],
        story="a0",
        page=4,
        page_has_picture=False,
        share=0.63,
        hole_px=630,
        width=700 if frame_id == "a4" else 300,
        type_scale=None,
        used=set(),
    )


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
def test_large_text_only_hole_has_a_measured_rows_offer(frame_id: str) -> None:
    choice, refusals = _offer(frame_id)
    assert choice is not None, [(r.params.get("form"), r.params.get("cause")) for r in refusals]
    assert choice.form == "rows"
    assert len(choice.stories) >= 4
    assert len(choice.stories) <= STYLE.pages.shape("long").band_max
    assert choice.height_px + page_end_band.KICKER_AIR_PX + page_end_band.FOOT_AIR_PX <= 630


@pytest.mark.parametrize("frame_id", ["a4", "phone"])
@pytest.mark.parametrize("desk_id", ["news", "essays"])
def test_large_text_hole_prints_the_chosen_band_on_the_page(desk_id: str, frame_id: str) -> None:
    plan, facts = _with_spares(STYLE, spares=12)
    style = STYLE
    if desk_id == "essays":
        style = _second_consumer(STYLE)
    # The first spare belongs to another desk. It ranks first but must not enter the band.
    sources: dict[str, str | None] = {
        item.source_id: "youtube" if item.item_id == "m0" else desk_id for item in facts.values()
    }
    plan = edit(edition(*facts.values(), source_desks=sources), style=style)
    if frame_id == "a4":
        mark = _line(x_px=414, y_px=260, w_px=306, h_px=90, group="body:4", mark=True)
        other = _line(x_px=74, y_px=260, w_px=306, h_px=90, group="body:2")
    else:
        mark = _line(x_px=22, y_px=180, w_px=346, h_px=60, group="body:4", mark=True)
        other = _line(x_px=22, y_px=120, w_px=346, h_px=60, group="body:2")
    paper = _closing_paper(
        mark.model_copy(update={"item_id": "a0"}), other.model_copy(update={"item_id": "a0"})
    )
    record = next(iter(paper.printed_bodies.values()))
    paper = paper.model_copy(
        update={
            "frame_id": frame_id,
            "printed_bodies": {"a0": SimpleNamespace(**{**record.__dict__, "item_id": "a0"})},
        }
    )
    final = pages.page_end.fill_last_page(paper, plan, style, facts, CUTS)
    items = {
        part.item_id
        for part in final.pages[0].primitives
        if (part.group_id or "").startswith("preview:band:a0") and part.item_id
    }
    assert 4 <= len(items) <= STYLE.pages.shape("long").band_max
    assert items <= {f"m{i}" for i in range(1, 12)}
    assert any(
        reason.code == "page_end.band_form"
        and reason.params["form"] == "rows"
        and reason.params["cause"] == "chosen"
        and float(str(reason.params["hole_share"])) > 0.5
        for reason in final.findings
    )


def test_form_reason_names_its_style_limits() -> None:
    shape = STYLE.pages.shape("long")
    reason = page_end_band.form_reason("a0", 4, 0.63, "rows", "chosen", shape)
    row = next(form for form in shape.band_forms if form.name == "rows")
    assert reason.params["band_max"] == shape.band_max
    assert reason.params["rows"] == row.rows
    assert reason.params["max_share"] == row.max_share


def test_style_story_limit_bounds_the_selected_rows() -> None:
    shape = STYLE.pages.shape("long").model_copy(update={"band_max": 2})
    choice, _ = _offer("a4", shape=shape)
    assert choice is not None
    assert len(choice.stories) == 2


def test_row_limit_is_not_artificially_capped_by_the_schema() -> None:
    shape = STYLE.pages.shape("long")
    row = next(form for form in shape.band_forms if form.name == "rows")
    generous = type(row).model_validate({**row.model_dump(), "rows": 50})
    assert generous.rows == 50
    forms = [generous if form.name == "rows" else form for form in shape.band_forms]
    choice, _ = _offer("a4", shape=shape.model_copy(update={"band_forms": forms, "band_max": 2}))
    assert choice is not None and len(choice.stories) == 2


def test_row_limit_is_a_data_only_parameter() -> None:
    shape = STYLE.pages.shape("long")
    forms = [
        form.model_copy(update={"rows": 2}) if form.name == "rows" else form
        for form in shape.band_forms
    ]
    limited, _ = _offer("a4", shape=shape.model_copy(update={"band_forms": forms}))
    generous, _ = _offer("a4", shape=shape)
    assert limited is not None and generous is not None
    assert len(limited.stories) == 4
    assert len(generous.stories) > len(limited.stories)


def test_a_sparse_offer_never_invents_stories() -> None:
    choice, _ = _offer("a4", ids=["m0"])
    assert choice is not None
    assert choice.stories == ("m0",)


def test_form_selection_measures_the_gap_above_a_foot_band(monkeypatch) -> None:
    shape = STYLE.pages.shape("long")
    row = next(form for form in shape.band_forms if form.name == "rows")
    forms = [
        row.model_copy(
            update={"name": "short-foot", "anchor": "foot", "min_share": 0, "max_share": 1}
        ),
        row.model_copy(
            update={"name": "tall-after", "anchor": "after", "min_share": 0, "max_share": 1}
        ),
    ]
    shape = shape.model_copy(update={"band_forms": forms})

    def fitted(*args, form, **kwargs):
        height = 100 if form.anchor == "foot" else 400
        return page_end_band.BandChoice(form.name, [], ("one",), height, anchor=form.anchor), ""

    monkeypatch.setattr(page_end_band, "_fitted", fitted)
    choice, _ = _offer("a4", shape=shape)
    assert choice is not None
    assert choice.form == "tall-after"
