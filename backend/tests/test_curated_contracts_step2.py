"""Step 2's page-plan additions: a palette slot, a page that breathes, a finding, a number.

These are the five fields the composer needs once it draws a whole edition (TASK-DK0373,
split.md §3). Each is proved here, on the contract, before any composer uses it: a field
that only the composer reads is a field nobody has checked.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import (
    Page,
    PagePlan,
    Palette,
    Primitive,
    Provenance,
    TextLine,
)


def _text(**extra: Any) -> Primitive:
    """A one-line text primitive; `extra` carries the fields under test."""
    return Primitive(
        type="text",
        x_px=74,
        y_px=136,
        w_px=306,
        h_px=24,
        role="body",
        cut="newsreader-400-opsz16",
        size_px=15,
        line_px=24,
        lines=[TextLine(text="one line", width_px=80)],
        **extra,
    )


def test_a_primitive_carries_a_palette_slot_and_not_a_hex() -> None:
    """§2.10: the plan holds resolved values, so a colour is a slot the plan resolves."""
    assert _text().tone == "ink"
    assert _text(tone="accent").tone == "accent"
    with pytest.raises(ValidationError):
        _text(tone="#9c7538")


def test_every_palette_slot_a_primitive_may_name_exists() -> None:
    """A slot with no palette entry would draw nothing, so the plan refuses it."""
    palette = _palette()
    for slot in ("ink", "chalk", "accent", "stock", "soft", "paper", "mat"):
        assert getattr(palette, slot) is not None
        assert _text(tone=slot).tone == slot


def test_a_page_may_breathe() -> None:
    """check.mjs's `data-air`: only the cover and the lead opener may carry a void."""
    assert _page().air is False
    assert _page(air=True).air is True


def test_a_page_states_a_finding_as_a_structured_reason() -> None:
    """§2.10: a page that shows a rule's limit says which, as `{kind, code, params}`."""
    finding = Reason(kind="limit", code="page.falls_short", params={"slack_px": 168})
    assert _page(finding=finding).finding == finding
    with pytest.raises(ValidationError):
        _page(finding="the page falls 168 px short")


def test_the_plan_records_its_badness_and_the_scale_it_kept() -> None:
    """The fit search's cost and its step, so a later step sees a regression as a number."""
    plan = _plan()
    assert plan.badness is None
    assert plan.scale_step == 0.0
    plan = _plan(badness=1240.5, scale_step=0.5)
    assert (plan.badness, plan.scale_step) == (1240.5, 0.5)


def test_the_reader_reads_the_same_plan_back() -> None:
    """The fields are in the JSON the reader parses, so a browser cannot need the style."""
    plan = _plan(badness=12.0, scale_step=-0.5)
    raw = plan.model_dump_json()
    assert PagePlan.model_validate_json(raw) == plan
    assert json.loads(raw)["pages"][0]["primitives"][0]["tone"] == "ink"


def _page(**extra: Any) -> Page:
    return Page(n=1, role="body", slack_px=0, primitives=[_text()], **extra)


def _palette() -> Palette:
    return Palette(
        stock="#31423a",
        accent="#9c7538",
        paper="#f2eee4",
        ink="#1b221f",
        chalk="#efe9db",
        soft="#1b221f",
        mat="#e7dfc9",
    )


def _plan(**extra: Any) -> PagePlan:
    return PagePlan(
        schema_version="1",
        edition_id="probe",
        frame_id="a4",
        provenance=Provenance(
            engine="curated",
            engine_version="1",
            style_name="magazine",
            style_version="1",
            contract_versions={"facts": "1", "editorial": "1", "style": "1", "page_plan": "1"},
        ),
        palette=_palette(),
        pages=[_page()],
        **extra,
    )


def test_a_rows_primitive_prints_its_rows_as_lines() -> None:
    """A list of rows is lines the composer set: without them the reader has nothing to draw."""
    rows = Primitive(
        type="rows",
        x_px=74,
        y_px=900,
        w_px=306,
        h_px=48,
        role="row",
        lines=[
            TextLine(text="01 First track", width_px=120),
            TextLine(text="02 Second", width_px=110),
        ],
    )
    assert len(rows.lines) == 2
    with pytest.raises(ValidationError):
        Primitive(type="rows", x_px=0, y_px=0, w_px=10, h_px=10, role="row")


def test_a_style_primitive_chooses_a_palette_slot() -> None:
    """The designer picks the slot (page kit §6: labels and notes are the accent)."""
    from app.curated.contracts.style import Primitive as StylePrimitive

    assert StylePrimitive(type="text", text="The lead").tone is None
    assert StylePrimitive(type="text", text="The lead", tone="accent").tone == "accent"
    with pytest.raises(ValidationError):
        StylePrimitive(type="text", text="The lead", tone="#9c7538")  # type: ignore[bad-argument-type]
