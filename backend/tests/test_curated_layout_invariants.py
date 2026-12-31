"""The canonical layout invariants: clean fixtures pass, each old defect fires.

The fixtures are synthetic and deterministic (no DB, network, compose or clock); the
same corpus is the harness's `--fixtures` calibration, so this test is the falsifier that
a check cannot silently stop firing or a clean page cannot start failing.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.curated.critic.invariants import (
    BLIND_COLUMN_BALANCE_RATIO,
    BLIND_INTERIOR_GAP_SHARE,
    INVARIANT_CODES,
    check_invariants,
    frame_parity,
)
from tests.curated_critic_fixture import STYLE
from tests.curated_layout_invariants_fixtures import (
    clean_scenarios,
    witness_scenarios,
)


def _outcome(scenario):
    world = scenario.world
    return check_invariants(world.plan, world.editorial, world.facts, world.style)


def test_the_clean_corpus_passes_every_invariant_across_frames() -> None:
    """Every clean world is silent, including the a4 and phone fixtures."""
    for scenario in clean_scenarios():
        outcome = _outcome(scenario)
        assert outcome.findings == (), (scenario.name, [one.to_dict() for one in outcome.findings])
        assert outcome.verdict == "pass"


def test_every_known_defect_witness_fires_its_expected_code() -> None:
    """Red-first: each retest defect class still turns the canonical harness red."""
    for scenario in witness_scenarios():
        outcome = _outcome(scenario)
        codes = {one.code for one in outcome.findings}
        if scenario.expected:
            assert scenario.expected in codes, (scenario.name, scenario.expected, sorted(codes))
        else:
            assert outcome.findings == (), (scenario.name, sorted(codes))
    observed = {one.code for scenario in witness_scenarios() for one in _outcome(scenario).findings}
    parity = {one.code for one in frame_parity(STYLE, ["a4"])}
    assert observed | parity == set(INVARIANT_CODES), sorted(
        set(INVARIANT_CODES) - observed - parity
    )


def test_identity_once_catches_a_repeated_item_and_a_repeated_picture() -> None:
    """Previous retest classes: duplicate story and duplicate cover/lead photo."""
    by_name = {one.name: one for one in witness_scenarios()}
    item = _outcome(by_name["witness-item-twice"])
    assert any(one.params.get("source_rule") == "once.twice" for one in item.findings)
    picture = _outcome(by_name["witness-picture-twice"])
    assert any(
        one.code == "edition.picture_once" and one.params.get("count") == 2
        for one in picture.findings
    )


def test_text_repeat_catches_sentence_and_standfirst_without_committing_prose() -> None:
    """The finding carries a hash and counts, never the repeated words."""
    by_name = {one.name: one for one in witness_scenarios()}
    for name, check in (
        ("witness-sentence-repeat", "sentence_repeat"),
        ("witness-standfirst-repeat", "standfirst_repeat"),
    ):
        outcome = _outcome(by_name[name])
        found = [one for one in outcome.findings if one.params.get("check") == check]
        assert found, name
        payload = json.dumps([one.to_dict() for one in found])
        assert "river" not in payload and "quiet morning" not in payload


def test_continuation_and_band_boundaries_hold_and_fire() -> None:
    """Marker iff the story continues, and no band while its run stays open."""
    by_name = {one.name: one for one in witness_scenarios()}
    assert _outcome(by_name["witness-marker-fixed"]).findings == ()
    missing = _outcome(by_name["witness-marker-missing"])
    assert any(one.params.get("check") == "marker_missing" for one in missing.findings)
    extra = _outcome(by_name["witness-marker-extra"])
    assert any(one.params.get("check") == "marker_extra" for one in extra.findings)
    band = _outcome(by_name["witness-band-mid-story"])
    assert any(one.code == "band.story_boundary" for one in band.findings)


def test_title_policy_catches_stored_cut_missing_ellipsis_and_display_widow() -> None:
    """Mid-word cut, unmarked truncation and a single-word display line all fire."""
    by_name = {one.name: one for one in witness_scenarios()}
    mid = _outcome(by_name["witness-title-mid-word"])
    assert any(one.params.get("check") == "mid_word_cut" for one in mid.findings)
    ellipsis = _outcome(by_name["witness-title-ellipsis-missing"])
    assert any(one.params.get("check") == "ellipsis_missing" for one in ellipsis.findings)
    widow = _outcome(by_name["witness-title-widow"])
    assert any(one.code == "title.widow_policy" for one in widow.findings)


def test_measured_text_extent_and_fill_thresholds_follow_the_protocol() -> None:
    """Measured box height, overlap, and the blind fill thresholds fire on their witnesses."""
    by_name = {one.name: one for one in witness_scenarios()}
    overlap = _outcome(by_name["witness-text-overlap"])
    assert any(one.params.get("check") == "overlap_measured" for one in overlap.findings)
    short = _outcome(by_name["witness-box-height-short"])
    assert any(one.params.get("check") == "box_height_short" for one in short.findings)
    fill = _outcome(by_name["witness-space-fill"])
    assert any(one.code == "space.fill" for one in fill.findings)
    balance = _outcome(by_name["witness-column-balance"])
    assert any(
        one.params.get("check") in ("column_hole", "column_balance") for one in balance.findings
    )
    style = STYLE
    assert BLIND_INTERIOR_GAP_SHARE == float(style.labels["page.slack_max_share"]) == 0.25
    assert BLIND_COLUMN_BALANCE_RATIO == 2.5
    assert style.fit.slack_max_px > 0


def test_gallery_floor_title_and_kicker_are_separate_findings() -> None:
    """The old phone gallery class needs a floor, a title and the CH kicker."""
    by_name = {one.name: one for one in witness_scenarios()}
    floor = _outcome(by_name["witness-gallery-floor"])
    assert any(one.params.get("check") == "cell_floor" for one in floor.findings)
    title = _outcome(by_name["witness-gallery-title-missing"])
    assert any(one.params.get("check") == "title_missing" for one in title.findings)
    kicker = _outcome(by_name["witness-gallery-kicker-missing"])
    assert any(one.params.get("check") == "kicker_missing" for one in kicker.findings)


def test_contents_colophon_furniture_and_order_truth_fire() -> None:
    """Derived furniture and page/desk order are checked from the final plan."""
    by_name = {one.name: one for one in witness_scenarios()}
    for name, code in (
        ("witness-contents-ref", "contents.truth"),
        ("witness-contents-weights", "contents.truth"),
        ("witness-colophon-count", "colophon.truth"),
        ("witness-colophon-tiles", "colophon.truth"),
        ("witness-colophon-chart", "colophon.truth"),
        ("witness-furniture-label", "furniture.labels"),
        ("witness-order-pages", "edition.order"),
        ("witness-order-desks", "edition.order"),
    ):
        outcome = _outcome(by_name[name])
        assert code in {one.code for one in outcome.findings}, (name, code)


def test_frame_parity_requires_every_declared_frame() -> None:
    """A run that measures only one frame is blocked with frames.parity."""
    frames = [frame.frame_id for frame in STYLE.frames]
    assert frame_parity(STYLE, frames) == ()
    missing = frame_parity(STYLE, frames[:1])
    assert [one.code for one in missing] == ["frames.parity"]
    assert missing[0].frame == frames[1]


def test_the_invariant_modules_keep_section_names_in_the_contract_owner() -> None:
    """The critic keeps section names in contracts/minutes, not local literals or constants."""
    critic = Path(__file__).resolve().parents[1] / "app" / "curated" / "critic"
    names = ("more", "contents", "colophon", "cover")
    operators = ("==", "!=", "in", "not in")
    literals = [
        f"page.section {operator} {quote}{name}{quote}"
        for operator in operators
        for name in names
        for quote in ('"', "'")
    ]
    local_constants = (
        "FURNITURE_PAGE_SECTIONS",
        "MORE_SECTION",
        "COLOPHON_SECTION",
        "BACK_MATTER_SECTIONS",
    )
    offenders = []
    for path in sorted(critic.glob("invariant_*.py")):
        source = path.read_text()
        bad_literal = any(token in source for token in literals)
        bad_constant = any(
            line.strip().startswith(local_constants) and "=" in line for line in source.splitlines()
        )
        if bad_literal or bad_constant:
            offenders.append(path.name)
    assert not offenders, offenders
