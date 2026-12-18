"""The edition's contour: does the judge see a flat run of pages? (design §4.2, F4).

The first test builds two plans whose existing seven keys are identical, so a rank change
can only come from the new key. The last test takes the real 507-item day as a positive
control: its pacing is not flat, so the measure has something real to prefer.
"""

from __future__ import annotations

import json

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.page_plan import PagePlan
from app.curated.critic import sequence
from app.curated.critic.rhythm import flatness, rhythm, score
from app.curated.editor import DEFAULT_PRESET, PRESETS, Edition, edit
from app.curated.flow import compose, cuts_for
from app.curated.probes.review import CORPUS, _day_of, _real_pool, measured_day
from app.curated.styles import load_style
from tests.test_curated_critic_fixture import page, plan_of, text

STYLE = load_style("magazine")
FRAME = next(one for one in STYLE.frames if one.frame_id == "a4")


def _plan(contoured: bool) -> PagePlan:
    """Two measured spreads: one varied in signature and loudness, one deliberately flat."""
    big_role = "body"
    second_role = "note" if contoured else "body"
    second_small_w = 150 if contoured else 100
    return plan_of(
        [
            page(1, [text(74, 107, w=300, h=200, role=big_role, item_id="a")], role="body"),
            page(2, [text(74, 107, w=100, h=200, role="body", item_id="b")], role="body"),
            page(3, [text(74, 107, w=300, h=200, role=second_role, item_id="c")], role="body"),
            page(
                4,
                [text(74, 107, w=second_small_w, h=200, role="body", item_id="d")],
                role="body",
            ),
        ]
    )


def _composed_real_day(day: str) -> PagePlan:
    document = json.loads(measured_day(CORPUS / f"{day}.json").read_text())
    pool = _real_pool(document["items"])
    editorial = edit(
        Edition(
            edition_id=day,
            date=_day_of(document),
            pool=pool,
            reader_name="Dhruv",
            facts_version="corpus-1",
            preset=PRESETS[DEFAULT_PRESET],
            label=DEFAULT_PRESET,
            source_desks={},
        ),
        cut_rule=STYLE.body_cut,
        style=STYLE,
    )
    return compose(
        style=STYLE,
        plan=editorial,
        facts={item.item_id: item for item in pool},
        cuts=cuts_for(STYLE),
        frame_id="a4",
        judge=score,
    )


def test_one_flat_repeat_costs_and_a_contour_does_not() -> None:
    flat = _plan(contoured=False)
    contoured = _plan(contoured=True)
    assert flatness(rhythm(flat)) == 0.0
    assert flatness(rhythm(contoured)) > 0.0
    assert sequence.cost(flat) == pytest.approx(1.0)
    assert sequence.cost(contoured) == 0.0


def test_the_reason_names_pages_peaks_repeats_and_flatness() -> None:
    reason: Reason = sequence.reason(_plan(contoured=False))
    assert reason.kind == "critic" and reason.code == "critic.sequence"
    assert reason.params["pages"] == 2
    assert reason.params["peaks"] == 0
    assert reason.params["repeats"] == 1
    assert reason.params["flatness"] == 0.0
    assert str(reason.params["loudness"]).count(",") == 1


def test_the_new_key_decides_when_every_old_key_is_equal() -> None:
    """F4, isolated: keys 0..7 tie, key 10 must strictly prefer the contour."""
    flat, contoured = _plan(contoured=False), _plan(contoured=True)
    # `arrange._rank` prepends -cost to the judge's ten numbers; key 10 is sequence.
    flat_rank = (0.0, *score(flat, FRAME))
    contour_rank = (0.0, *score(contoured, FRAME))
    assert flat_rank[:8] == contour_rank[:8], (flat_rank, contour_rank)
    assert contour_rank[10] > flat_rank[10]
    assert contour_rank > flat_rank


@pytest.mark.skipif(not CORPUS.is_dir(), reason="the private corpus is absent")
def test_the_real_live_day_is_a_positive_control_for_contour() -> None:
    """The unmodified 507-item day has spread, so the measure is not scoring a void."""
    composed = _composed_real_day("live-2026-11-28-repaired")
    assert flatness(rhythm(composed)) > 0.0
    assert int(str(sequence.reason(composed).params["pages"])) > 1
