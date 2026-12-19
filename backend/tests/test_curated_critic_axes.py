"""The scout's Adopt-now readings: stated, never charged, never in the rank.

The editorial-quality scout's Adopt-now list adds four readings and one guard. Each new
reading is *stated*: it appears in the report and has a sentence in `words.json`, and it
never changes `badness` or the walk's rank tuple. The guard is the one place the critic
can veto a settling pass; the rank stays what it was.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.curated.contracts.common import Reason
from app.curated.contracts.editorial import Ledger, LedgerNumber
from app.curated.contracts.page_plan import TextLine
from app.curated.critic import readings, report, rhythm
from app.curated.critic.checks import Judge
from app.curated.critic.rules import check as check_rows
from app.curated.critic.rules import text as text_rules
from app.curated.flow import candidate_walk, compose_settle
from app.curated.flow.choices import Candidate, Composed
from tests.test_curated_critic_fixture import (
    LEFT,
    PLENTY,
    STYLE,
    TOP,
    editorial_of,
    page,
    plenty,
    text,
    world_of,
)

FRAME = next(frame for frame in STYLE.frames if frame.frame_id == "a4")
ART_DIRECTION = Path(__file__).resolve().parents[2] / "docs" / "art-direction.md"


def _body(chars: int, *, w: int = 306) -> Any:
    """One story body primitive, two broken lines, the longest `chars` characters."""
    primitive = text(LEFT, TOP, w=w, words="x" * chars, item_id="a1")
    lines = [
        TextLine(text="x" * chars, width_px=w),
        TextLine(text="x" * max(1, chars - 6), width_px=w),
    ]
    return primitive.model_copy(update={"lines": lines, "h_px": 48})


def _ledger() -> Ledger:
    number = LedgerNumber(key="edition.read", value=2.0, unit="minutes", sitting_minutes=2.0)
    sitting = LedgerNumber(key="edition.sitting", value=2.0, unit="minutes", sitting_minutes=2.0)
    return Ledger(sitting=sitting, numbers={"edition.read": number})


# --- item 2: critic.measure_off ---------------------------------------------------------


def test_measure_off_reports_a_column_outside_the_readable_measure() -> None:
    """The measure is characters per line; outside the style's range it is stated."""
    floor, ceil = STYLE.tokens.measure_floor_chars, STYLE.tokens.measure_ceil_chars
    narrow = world_of([page(1, [_body(floor - 10)]), plenty(2)])
    rows = text_rules.measure_off(narrow.context)
    assert [row.code for row in rows] == ["critic.measure_off"]
    params = rows[0].params
    assert params["cpl"] == floor - 10
    assert params["floor"] == floor
    assert params["ceil"] == ceil
    assert params["column_px"] == 306
    assert rows[0].page == 1

    wide = world_of([page(1, [_body(ceil + 10)]), plenty(2)])
    assert [row.code for row in text_rules.measure_off(wide.context)] == ["critic.measure_off"]

    comfortable = world_of([page(1, [_body((floor + ceil) // 2)]), plenty(2)])
    assert text_rules.measure_off(comfortable.context) == []


def test_measure_off_is_stated_and_never_charged_to_badness() -> None:
    """A stated reading appears in the report and does not move the critic's cost."""
    floor = STYLE.tokens.measure_floor_chars
    world = world_of([page(1, [_body(floor - 10)]), plenty(2)])
    rows = check_rows(world.plan, world.editorial, world.facts, STYLE)
    judged = report.critique(world.plan, world.editorial, world.facts, STYLE)
    tallied = report.build(world.plan, rows, style=STYLE)
    assert judged.badness == tallied.badness
    codes = [one.code for one in judged.stated]
    assert "critic.measure_off" in codes
    assert "critic.measure_off" not in [one.code for one in judged.findings]


# --- item 4: critic.axis_score and critic.variety_distance -----------------------------


def test_axis_score_is_a_structured_reason_with_a_bounded_score() -> None:
    """One blinded judge's 0-5 mark on one of the eight axes, as {kind, code, params}."""
    score = readings.axis_score("surprise_picture_fit", 4, "owner")
    assert score.kind == "critic"
    assert score.code == "critic.axis_score"
    assert score.params == {"axis": "surprise_picture_fit", "score": 4, "source": "owner"}
    for bad in (
        lambda: readings.axis_score("not an axis", 3, "human"),
        lambda: readings.axis_score("balance_space", 6, "human"),
        lambda: readings.axis_score("balance_space", -1, "human"),
        lambda: readings.axis_score("balance_space", 3, "machine"),
    ):
        with pytest.raises(ValueError):
            bad()
    assert len(readings.AXES) == 8


def test_every_reading_axis_has_a_rubric_row_in_art_direction() -> None:
    """The §13 rubric table documents every axis the readings accept, in the same order."""
    text = ART_DIRECTION.read_text(encoding="utf-8")
    section = text.split("## 13. ", 1)[1].split("\n## ", 1)[0]
    rows = [
        line
        for line in section.splitlines()
        if line.startswith("| ") and line.split("|")[1].strip().isdigit()
    ]
    keys: list[str] = []
    for row in rows:
        marker = row.split("(`", 1)
        assert len(marker) == 2, f"rubric row names no axis key: {row[:60]}"
        keys.append(marker[1].split("`)", 1)[0])
    assert keys == list(readings.AXES)


def test_the_report_carries_axis_scores_and_variety_distance() -> None:
    """The report path states both readings, with the words the colophon prints."""
    world = world_of(PLENTY)
    other = world_of([page(1, [_body(60)], section="elsewhere"), plenty(2)])
    judged = report.critique(
        world.plan,
        world.editorial,
        world.facts,
        STYLE,
        previous=other.plan,
        axis_scores=[("hierarchy_entry", 3, "human")],
    )
    codes = [one.code for one in judged.stated]
    assert "critic.axis_score" in codes
    assert "critic.variety_distance" in codes
    axis = next(one for one in judged.stated if one.code == "critic.axis_score")
    assert axis.params == {"axis": "hierarchy_entry", "score": 3, "source": "human"}
    far = next(one for one in judged.stated if one.code == "critic.variety_distance")
    assert 0.0 <= float(far.params["distance"]) <= 1.0
    assert "cover=" in str(far.params["parts"])
    stored = report.as_dict(judged)
    assert json.loads(json.dumps(stored)) == stored
    assert "stated" in stored
    assert "critic.variety_distance" in [one["code"] for one in stored["stated"]]
    printed = report.format_report(judged)
    assert "critic.variety_distance" in printed


def test_variety_distance_is_zero_against_itself_and_positive_across_editions() -> None:
    """A stated reading, not a failure: the distance is the module's own number."""
    world = world_of(PLENTY)
    other = world_of([page(1, [_body(60)], section="elsewhere"), plenty(2)])
    same = readings.variety_reason(world.plan, world.plan)
    assert same.code == "critic.variety_distance"
    assert same.kind == "critic"
    assert same.params["distance"] == 0.0
    apart = readings.variety_reason(world.plan, other.plan)
    assert float(apart.params["distance"]) > 0.0


def test_the_new_codes_have_sentences_in_words_json() -> None:
    """A code with no row in `words.json` is a reason the reader never sees."""
    for code in (
        "critic.measure_off",
        "critic.axis_score",
        "critic.variety_distance",
        "critic.badness_floor",
    ):
        assert code in STYLE.reason_text, code
        assert STYLE.reason_text[code].says, code
        assert STYLE.reason_text[code].control, code


# --- item 1: critic.badness_floor guard, never in the rank ------------------------------


def test_the_rank_tuple_does_not_include_badness() -> None:
    """The walk's rank is the judge's tuple; badness is not one of its keys."""
    world = world_of(PLENTY)
    editorial = editorial_of()
    numbers = rhythm.score(world.plan, FRAME)
    candidate = Candidate({}, {}, {}, editorial)
    _, rank = candidate_walk.rank(
        STYLE,
        editorial,
        {},
        {},
        FRAME,
        [0.0],
        lambda *_args: world.plan,
        lambda *_args: 0.0,
        rhythm.score,
        candidate,
    )
    assert len(rank) == 1 + len(numbers)
    assert rank[0] == numbers[0]
    assert rank[1] == 0.0
    assert rank[2:] == numbers[1:]


def test_a_settled_candidate_above_the_floor_is_refused() -> None:
    """The incumbent is kept, with the reason; a candidate under the floor is taken."""
    world = world_of(PLENTY)
    incumbent = world.plan.model_copy(
        update={"findings": [Reason(kind="layout", code="layout.test_incumbent", params={})]}
    )
    candidate = world.plan.model_copy(update={"findings": []})
    plan = editorial_of().model_copy(update={"ledger": _ledger()})
    style = STYLE.model_copy(update={"fit": STYLE.fit.model_copy(update={"badness_floor": 100.0})})
    winner = Composed(
        paper=incumbent,
        candidate=Candidate({}, {}, {}, plan),
        step=0.0,
    )
    calls: list[int] = []

    def pinned(_plan: Any, _winner: Any, _caps: Any) -> Any:
        calls.append(1)
        return candidate

    def badness_of(paper: Any) -> float:
        return 500.0 if paper is candidate else 10.0

    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts={},
        style=style,
        winner=winner,
        compose=lambda *_a, **_k: winner,
        pinned=pinned,
        badness=badness_of,
    )
    assert calls, "the guard never saw a settled candidate"
    codes = [one.code for one in kept.findings if one.code != "layout.settle_cycle"]
    assert codes == ["layout.test_incumbent", "critic.badness_floor"]
    reason = next(one for one in kept.findings if one.code == "critic.badness_floor")
    assert reason.kind == "critic"
    assert reason.params == {"badness": 500.0, "floor": 100.0}

    # The same candidate under the floor is taken, and the incumbent is not kept.
    kept_ok = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts={},
        style=style,
        winner=winner,
        compose=lambda *_a, **_k: winner,
        pinned=lambda _plan, _winner, _caps: candidate,
        badness=lambda _paper: 50.0,
    )
    codes_ok = [one.code for one in kept_ok.findings if one.code != "layout.settle_cycle"]
    assert codes_ok == []


def test_a_judge_without_documents_leaves_a_stated_floor_inert() -> None:
    """An axes-only judge has no badness: the floor cannot price, so the guard is inert."""
    world = world_of(PLENTY)
    style = STYLE.model_copy(update={"fit": STYLE.fit.model_copy(update={"badness_floor": 100.0})})
    judge = Judge(style.judge_axes)
    assert judge.badness(world.plan) is None
    incumbent = world.plan.model_copy(
        update={"findings": [Reason(kind="layout", code="layout.test_incumbent", params={})]}
    )
    candidate = world.plan.model_copy(update={"findings": []})
    plan = editorial_of().model_copy(update={"ledger": _ledger()})
    winner = Composed(paper=incumbent, candidate=Candidate({}, {}, {}, plan), step=0.0)
    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts={},
        style=style,
        winner=winner,
        compose=lambda *_a, **_k: winner,
        pinned=lambda _plan, _winner, _caps: candidate,
        badness=judge.badness,
    )
    codes = [one.code for one in kept.findings if one.code != "layout.settle_cycle"]
    assert "critic.badness_floor" not in codes
    assert "layout.test_incumbent" not in codes


def test_the_guard_is_inert_without_a_floor() -> None:
    """No style floor stated: the guard does nothing and the candidate is kept."""
    world = world_of(PLENTY)
    incumbent = world.plan.model_copy(
        update={"findings": [Reason(kind="layout", code="layout.test_incumbent", params={})]}
    )
    candidate = world.plan.model_copy(update={"findings": []})
    plan = editorial_of().model_copy(update={"ledger": _ledger()})
    winner = Composed(paper=incumbent, candidate=Candidate({}, {}, {}, plan), step=0.0)
    kept = compose_settle.settle_winner(
        plan=plan,
        variants=(),
        facts={},
        style=STYLE,
        winner=winner,
        compose=lambda *_a, **_k: winner,
        pinned=lambda _plan, _winner, _caps: candidate,
        badness=lambda _paper: 9999.0,
    )
    codes = [one.code for one in kept.findings if one.code != "layout.settle_cycle"]
    assert "critic.badness_floor" not in codes
    assert "layout.test_incumbent" not in codes
