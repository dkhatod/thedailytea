"""The curated run: the same inputs give the same bytes, on every frame the style declares.

`compose_plans` is the pure step of the curated path (plan step 5): an editorial plan and
its facts in, one page plan per frame and the critic's summary out. It reads no clock and
makes no uuid, so determinism is a property of the code rather than of the run: the seven
fixture editions compose to the same bytes twice, in any order.

A second property belongs here too: every frame the style declares gets its own plan. The
phone is not a scale of the sheet — it is a second plan, and ADR-0089 §3 stores one row per
frame.
"""

from __future__ import annotations

import json

import pytest

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.contracts.editorial import EditorialPlan
from app.curated.contracts.style import Style
from app.curated.styles import load_style
from app.services.curated_compose import (
    CuratedFailure,
    compose_plans,
    composer_plan,
    frozen_style,
    stored_plans,
)
from tests.curated_fixture import load_editions, load_facts


def bytes_of(style: Style, edition: EditorialPlan) -> dict[str, bytes]:
    """One edition's stored documents per frame, as the bytes a row would hold."""
    plans = compose_plans(style=style, editorial=edition, facts=load_facts())
    return {frame: json.dumps(plan).encode() for frame, plan in stored_plans(plans).items()}


def test_the_seven_fixture_editions_compose_to_identical_bytes_twice() -> None:
    """Same inputs, same bytes: nothing in the run orders itself by a set or a clock."""
    style = load_style()
    for edition in load_editions():
        first = bytes_of(style, edition)
        second = bytes_of(style, edition)
        assert first == second, edition.edition_id


def test_every_frame_the_style_declares_gets_its_own_plan() -> None:
    """A frame is a plan, not a scale: the style's frames each draw the same edition."""
    style = load_style()
    edition = load_editions()[0]
    plans = compose_plans(style=style, editorial=edition, facts=load_facts())
    assert list(plans.page_plans) == [frame.frame_id for frame in style.frames]
    for frame_id, plan in plans.page_plans.items():
        assert plan.frame_id == frame_id
        assert plan.edition_id == edition.edition_id


def test_the_version_names_the_engine_and_the_schema() -> None:
    """`composer_version` is `curated/<schema>`, so a row says which engine drew it."""
    plans = compose_plans(style=load_style(), editorial=load_editions()[0], facts=load_facts())
    # Facts-keep (23 Nov 2026): ADR-0097 shape facts raise the curated schema to 4, and
    # the composer version names the schema it drew with.
    assert plans.version == f"curated/{SCHEMA_VERSION}"


def test_the_composer_plan_holds_the_editorial_plan_and_a_summary_per_frame() -> None:
    """What `editions.composer_plan` keeps: the editorial plan and per-frame badness.

    The critic's finding *list* stays the dev tool's; the edition keeps what it costs.
    """
    style = load_style()
    edition = load_editions()[0]
    stored = composer_plan(compose_plans(style=style, editorial=edition, facts=load_facts()))
    assert set(stored) == {"editorial", "critic", "left_out"}
    assert stored["left_out"] == [], "a pool whose facts all build refuses nothing"
    editorial = stored["editorial"]
    assert isinstance(editorial, dict)
    assert editorial["edition_id"] == edition.edition_id
    assert len(editorial["features"]) == len(edition.features)
    critic = stored["critic"]
    assert isinstance(critic, dict)
    assert list(critic) == [frame.frame_id for frame in style.frames]
    for summary in critic.values():
        assert set(summary) == {
            "edition_id",
            "pages",
            "badness",
            "findings",
            "by_rule",
            "by_page",
            "worst_page",
            "left_out",
        }
        assert isinstance(summary["findings"], int)
        assert isinstance(summary["by_rule"], dict)


def test_a_frozen_layout_names_the_style_and_carries_no_legacy_schema() -> None:
    """A curated edition freezes its style. No `schema` key, so `layout_schema` stays NULL."""
    style = load_style()
    frozen = frozen_style(style)
    assert frozen["engine"] == "curated"
    assert frozen["style"] == {"name": style.name, "version": style.version}
    frames = frozen["frames"]
    assert isinstance(frames, list)
    assert [frame["frame_id"] for frame in frames] == [frame.frame_id for frame in style.frames]
    assert "schema" not in frozen


def test_an_engine_fault_becomes_a_refusal_with_its_own_code() -> None:
    """A `ValueError` that is not one of the engine's refusals still fails honestly.

    A fault must not reach the reader as a bare `compose_failed`: the reason says which
    stage it happened at and that it was a fault (`params.error == "value"`), and the
    traceback stays in the log rather than in a stored reason.
    """
    failure = CuratedFailure("compose", ValueError("zip() argument 2 is longer than argument 1"))
    assert failure.reason == {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "error": "value"},
    }


def test_a_refusal_names_its_stage_and_carries_no_prose() -> None:
    """A failure is `{kind, code, params}`: the stage it failed at, and a short code."""
    with pytest.raises(CuratedFailure) as raised:
        compose_plans(
            style=load_style(),
            editorial=load_editions()[0],
            facts=load_facts(),
            frames=["no-such-frame"],
        )
    assert raised.value.code == "curated-failed"
    assert raised.value.reason == {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "error": "flow"},
    }


def test_exhibit_refusal_has_a_specific_safe_reason() -> None:
    from app.curated.flow.errors import ExhibitPlateTooTall, FlowError

    reason = CuratedFailure("compose", ExhibitPlateTooTall("private text")).reason
    assert reason == {
        "kind": "composer",
        "code": "curated-failed",
        "params": {"stage": "compose", "error": "exhibit_plate_too_tall"},
    }
    assert CuratedFailure("compose", FlowError("private text")).reason["params"] == {
        "stage": "compose",
        "error": "flow",
    }


def test_real_oversized_exhibit_reaches_job_failure_result() -> None:
    """A 500-word lead title is words no page can print: the job records the refusal."""
    from app.services.job_failures import failure_result
    from tests.test_curated_exhibit import STYLE, _plan, _story_facts

    plan = _plan("reading")
    assert plan.lead is not None
    facts = _story_facts()
    lead = facts[plan.lead]
    facts[plan.lead] = lead.model_copy(update={"title": " ".join(["Democracy"] * 500)})
    with pytest.raises(CuratedFailure) as raised:
        compose_plans(style=STYLE, editorial=plan, facts=facts, frames=("phone",))
    assert failure_result(raised.value) == {
        "reason": {
            "kind": "composer",
            "code": "curated-failed",
            "params": {"stage": "compose", "error": "exhibit_plate_too_tall"},
        }
    }


def test_the_fit_law_refuses_the_shape_that_used_to_overhang_the_foot() -> None:
    """D40 and the fit law (page-shapes, 1 December): the overhang is refused, not reported.

    This was the negative control for `services/curated_compose.py`'s old job-level refusal:
    the form renderer's page drew a full-page ground with a numeral standing past the foot,
    and the paper had to print it with `off_page.past_foot` on the plan. The fit law now owns
    that shape (BRIEF-B1b): the diptych's title region needs 1334 px in a 1089 px room, so the
    desk falls to `watch.p1` and nothing stands past the foot. The claim that survives is the
    one this lane keeps: the job composes, no block refuses, and the art rule stays silent
    because it has nothing to report — the fit record is the author of the refusal.
    """
    from tests.test_curated_form_renderer import _compose

    heights = {frame.frame_id: frame.height_px for frame in load_style().frames}
    plans = _compose(2)
    for frame_id in ("a4", "phone"):
        plan = plans.page_plans[frame_id]
        codes = [one.code for one in plan.findings]
        refused = [one for one in plan.findings if one.code == "fit.shape_refused"]
        assert refused, (frame_id, codes)
        assert int(refused[0].params["needed_px"]) > int(refused[0].params["room_px"])
        assert "page_unsettable" not in codes, "only a block taller than its page refuses the job"
        deepest = max(
            (part.y_px + part.h_px for page in plan.pages for part in page.primitives),
            default=0,
        )
        assert deepest <= heights[frame_id], (
            f"{frame_id}: ink at {deepest} stands past the {heights[frame_id]} px foot, and no "
            "shape refused itself for it"
        )
