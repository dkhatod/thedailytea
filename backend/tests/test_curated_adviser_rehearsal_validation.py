"""Validation, refusal probes, menu scope, sidecar privacy and empty-menu rehearsal witnesses."""

from __future__ import annotations

import copy
import datetime as dt
from collections.abc import Mapping
from typing import Any

import pytest

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.editor.constants import FEATURES_PER_SITTING
from app.curated.editor.lead import eligible_leads
from app.curated.editor.modes import minutes
from app.services.jcs import jcs_bytes
from tests import adviser_rehearsal as adviser
from tests.adviser_rehearsal_case import (
    BASE_PROPOSAL,
    DOCS,
    FIXTURE_RECORD_A,
    FIXTURE_RECORD_B,
    PROBES,
    PROSE_EXPECTED,
    SCOPE_DIGEST,
    SCOPE_DOCUMENT,
    assert_paper_bytes_equal,
    bundle,
    evaluate_probe,
    result_fields,
)


def test_fixture_digests_and_records_recompute_byte_for_byte() -> None:
    assert len(jcs_bytes(SCOPE_DOCUMENT)) == 1875
    assert SCOPE_DIGEST == "sha256:22b584a5199284737757fa30830df0667a0a2db720ec2a4452866987cbfbe0fd"
    assert DOCS["scope"]["scoped_input_digest"] == SCOPE_DIGEST
    assert len(jcs_bytes(BASE_PROPOSAL)) == 366
    assert adviser.digest(BASE_PROPOSAL) == (
        "sha256:70b3b8800ac52ca1ff5d2a808a61d6d6b0671b8124f3328315bb235aa5c95b98"
    )
    assert len(jcs_bytes(FIXTURE_RECORD_A)) == 608
    assert adviser.digest(FIXTURE_RECORD_A) == (
        "sha256:7ea02b72cc61279719535c0211744a01321b864348b168afe46cd72082efa1c8"
    )
    assert len(jcs_bytes(FIXTURE_RECORD_B)) == 846
    assert adviser.digest(FIXTURE_RECORD_B) == (
        "sha256:863b4b06e8172c16c541005e6c7e5d5a7c7018c79f05271ea93bccb632672a7e"
    )
    rebuilt_a = adviser.absent_record(SCOPE_DOCUMENT, SCOPE_DIGEST, "no_proposal")
    assert jcs_bytes(rebuilt_a) == jcs_bytes(FIXTURE_RECORD_A)
    verdict = adviser.validate_proposal(BASE_PROPOSAL, SCOPE_DOCUMENT, SCOPE_DIGEST)
    assert verdict.status == "accepted"
    rebuilt_b = adviser.seal_record(SCOPE_DOCUMENT, SCOPE_DIGEST, verdict)
    assert jcs_bytes(rebuilt_b) == jcs_bytes(FIXTURE_RECORD_B)
    expected_outcome_digests = (
        "sha256:35bfaea0aa17832ed36be08374b69584299eedc95a93b99c6e5b33c28d89188f",
        "sha256:e15a7f6ea165f93d4062e756fc8299b799882763834c700a7e1c5eed081b3408",
        "sha256:e92dfffb2068ecffb90e3e4ea1eb32420471ed7ab0b3086f3a995f5c1c380fb6",
        "sha256:b5a7d1494571ac598042680622c172059b5125ac6826b55f0ed8c1e80095b3ee",
    )
    examples = DOCS["outcomes"]["examples"]
    assert len(examples) == len(expected_outcome_digests)
    for example, expected in zip(examples, expected_outcome_digests, strict=True):
        assert adviser.digest(example) == expected
    proposal_digest = adviser.digest(BASE_PROPOSAL)
    rebuilt = (
        adviser.outcome_entry(
            SCOPE_DOCUMENT,
            SCOPE_DIGEST,
            FIXTURE_RECORD_A,
            None,
            "compile",
            "baseline",
            FIXTURE_RECORD_A["reason"]["code"],
            FIXTURE_RECORD_A["reason"]["params"],
        ),
        adviser.outcome_entry(
            SCOPE_DOCUMENT,
            SCOPE_DIGEST,
            FIXTURE_RECORD_B,
            proposal_digest,
            "compile",
            "compiled_as_advised",
            "editor.advice_accepted",
            FIXTURE_RECORD_B["reason"]["params"],
        ),
        adviser.outcome_entry(
            SCOPE_DOCUMENT,
            SCOPE_DIGEST,
            FIXTURE_RECORD_B,
            proposal_digest,
            "compile",
            "fallback_baseline",
            "editor.advice_fallback_baseline",
            {
                "decision_kind": "lead",
                "option": "opt-03",
                "baseline_option": "opt-01",
                "cause": "page_unsettable",
            },
        ),
        adviser.late_outcome(SCOPE_DOCUMENT, SCOPE_DIGEST, FIXTURE_RECORD_A, proposal_digest),
    )
    for built, example in zip(rebuilt, examples, strict=True):
        assert jcs_bytes(built) == jcs_bytes(example)
    assert adviser.record_errors(FIXTURE_RECORD_A) == []
    assert adviser.record_errors(FIXTURE_RECORD_B) == []
    assert all(adviser.outcome_errors(one) == [] for one in examples)


def test_host_menu_and_scope_are_bounded_closed_and_reproducible() -> None:
    world = bundle().world
    assert len(world.choices) == 6
    assert len(world.choices) <= FEATURES_PER_SITTING["long"] == 10
    assert list(world.option_items) == [f"opt-{n:02d}" for n in range(1, 7)]
    assert list(world.option_items.values()) == [choice.item_id for choice in world.choices]
    assert [choice.item_id for choice in eligible_leads(world.placements)] == list(
        world.option_items.values()
    )
    weights = [world.option_placements[option].weight for option in world.option_items]
    assert weights == sorted(weights, reverse=True)
    allowed = set(SCOPE_DOCUMENT["features_schema"]["allowed_keys"])
    excluded = set(SCOPE_DOCUMENT["features_schema"]["excluded"])
    assert "art_capacity" in excluded
    for option_id, features in world.option_features.items():
        placement = world.option_placements[option_id]
        choice = next(
            choice for choice in world.choices if choice.item_id == placement.item.item_id
        )
        assert set(features) == allowed
        assert not set(features) & excluded
        assert all(
            isinstance(value, (str, int)) and not isinstance(value, bool)
            for value in features.values()
        )
        assert features["weight"] == placement.weight
        assert features["minutes"] == minutes(placement.item)
        assert features["mode"] == placement.mode in {"full", "preview", "notice"}
        assert features["kind"] == placement.item.kind
        assert features["desk"] in world.style.desk_ids()
        assert (
            features["rule"]
            == choice.reason.params["rule"]
            in {
                "reading_or_marked",
                "heaviest_notice",
            }
        )
    assert world.scope_digest == adviser.digest(world.scope)
    assert world.scope["policy"] == SCOPE_DOCUMENT["policy"]
    assert world.scope["features_schema"] == SCOPE_DOCUMENT["features_schema"]
    captured = world.scope["captured_inputs"]
    assert set(captured) == {
        "paper_scope",
        "local_date",
        "facts_schema",
        "style_revision",
        "capture_ref",
    }
    assert "now" not in captured and "edition_id" not in captured
    assert "trigger" not in captured and "request_id" not in captured
    same = adviser.build_world(edition_id="ed-2")
    assert same.scope == world.scope
    assert same.scope_digest == world.scope_digest
    changed = adviser.build_world(day=dt.date(2026, 11, 16))
    assert changed.scope_digest != world.scope_digest


@pytest.mark.parametrize("probe", PROBES, ids=lambda one: one["id"])
def test_33_probes_fail_closed_and_compile_the_declared_branch(
    probe: Mapping[str, Any],
) -> None:
    data = bundle()
    world = data.world
    empty_world = data.empty_world
    baseline_paper = data.baseline_paper
    advised_paper = data.advised_paper
    empty_baseline_paper = data.empty_baseline_paper
    live_records = data.live_records
    probe_bundle = evaluate_probe(
        probe,
        world=world,
        empty_world=empty_world,
        scope=SCOPE_DOCUMENT,
        scope_digest=SCOPE_DIGEST,
        base_proposal=BASE_PROPOSAL,
        absent_record=FIXTURE_RECORD_A,
        accepted_record=FIXTURE_RECORD_B,
        baseline_paper=baseline_paper,
        empty_baseline_paper=empty_baseline_paper,
        advised_paper=advised_paper,
    )
    result = result_fields(probe_bundle)
    for key, expected_value in probe["expected"].items():
        if key in PROSE_EXPECTED:
            continue
        assert result.get(key) == expected_value, f"{probe['id']} {key}"
    record = probe_bundle["record"]
    compilation = probe_bundle["compilation"]
    assert adviser.record_errors(record) == []
    assert adviser.outcome_errors(probe_bundle["compile_entry"]) == []
    assert probe_bundle["compile_entry"]["record_digest"] == adviser.digest(record)
    assert probe_bundle["compile_entry"]["outcome"] == compilation.outcome
    assert probe_bundle["compile_entry"]["reason"]["code"] == compilation.reason_code
    if record["status"] == "refused":
        assert record["proposal_digest"] is None
        assert "accepted_order" not in record
        assert record["reason"]["params"]["why"] == probe["expected"][
            "record_reason_code"
        ].removeprefix("editor.advice_refused_")
    late_entry = probe_bundle["late_entry"]
    if late_entry is not None:
        assert adviser.outcome_errors(late_entry) == []
        assert (
            probe_bundle["sealed_before"] is not None and probe_bundle["sealed_after"] is not None
        )
        assert adviser.digest(probe_bundle["sealed_before"]) == adviser.digest(
            probe_bundle["sealed_after"]
        )
        assert adviser.digest(record) == adviser.digest(probe_bundle["sealed_before"])
        assert late_entry["record_digest"] == adviser.digest(record)
        assert late_entry["proposal_digest"] is not None
    if result["baseline"]:
        assert_paper_bytes_equal(compilation.paper, probe_bundle["baseline_paper"])
    else:
        assert not adviser.papers_equal(compilation.paper, probe_bundle["baseline_paper"])
        assert_paper_bytes_equal(compilation.paper, probe_bundle["advised_paper"])
        assert result["realized_lead"] == "opt-03"
    live = evaluate_probe(
        probe,
        world=world,
        empty_world=empty_world,
        scope=world.scope,
        scope_digest=world.scope_digest,
        base_proposal=live_records["proposal"],
        absent_record=live_records["absent"],
        accepted_record=live_records["accepted"],
        baseline_paper=baseline_paper,
        empty_baseline_paper=empty_baseline_paper,
        advised_paper=advised_paper,
    )
    live_result = result_fields(live)
    for key, expected_value in probe["expected"].items():
        if key in PROSE_EXPECTED:
            continue
        assert live_result.get(key) == expected_value, f"live {probe['id']} {key}"
    assert adviser.record_errors(live["record"]) == []
    assert adviser.outcome_errors(live["compile_entry"]) == []
    if live["late_entry"] is not None:
        assert adviser.outcome_errors(live["late_entry"]) == []
        assert adviser.digest(live["sealed_before"]) == adviser.digest(live["sealed_after"])


def test_extras_cover_raw_bytes_and_post_seal_malformed_or_stale() -> None:
    data = bundle()
    world = data.world
    baseline_paper = data.baseline_paper
    advised_paper = data.advised_paper
    live_records = data.live_records
    for raw in (b"{not json", b"[]", b'"scalar"'):
        verdict = adviser.validate_proposal(raw, world.scope, world.scope_digest)
        assert verdict.status == "refused"
        assert verdict.code == "editor.advice_refused_malformed"
        assert verdict.params["why"] == "malformed"
        record = adviser.seal_record(world.scope, world.scope_digest, verdict)
        assert adviser.record_errors(record) == []
        assert record["proposal_digest"] is None
        assert "accepted_order" not in record
    stale = copy.deepcopy(live_records["proposal"])
    stale["scoped_input_digest"] = "sha256:" + "0" * 64
    malformed = copy.deepcopy(live_records["proposal"])
    malformed["provenance"] = {"strategy_id": "self-supplied"}
    for sealed, proposal, expected_code in (
        (live_records["accepted"], stale, "editor.advice_refused_stale_scope"),
        (live_records["absent"], malformed, "editor.advice_refused_malformed"),
    ):
        before = copy.deepcopy(sealed)
        delivery = adviser.deliver(proposal, world.scope, world.scope_digest, sealed_record=sealed)
        assert delivery.verdict.status == "refused"
        assert delivery.verdict.code == expected_code
        assert delivery.late_entry is None
        assert delivery.record == sealed
        assert adviser.digest(delivery.sealed_before) == adviser.digest(before)
        assert adviser.digest(delivery.sealed_after) == adviser.digest(before)
        assert adviser.record_errors(delivery.record) == []
        assert delivery.record["proposal_digest"] == before["proposal_digest"]
    assert live_records["accepted"]["status"] == "accepted"
    assert live_records["absent"]["status"] == "absent"
    after_stale = adviser.compile_record(
        world, live_records["accepted"], baseline_paper, cache={"opt-03": advised_paper}
    )
    assert after_stale.outcome == "compiled_as_advised"
    assert_paper_bytes_equal(after_stale.paper, advised_paper)
    after_malformed = adviser.compile_record(world, live_records["absent"], baseline_paper)
    assert after_malformed.outcome == "baseline"
    assert_paper_bytes_equal(after_malformed.paper, baseline_paper)
    raw_proposal = copy.deepcopy(live_records["proposal"])
    raw_proposal["title"] = "A secret headline"
    raw_proposal["content"] = "body words"
    raw_delivery = adviser.deliver(raw_proposal, world.scope, world.scope_digest)
    assert raw_delivery.verdict.code == "editor.advice_refused_malformed"
    assert raw_delivery.record["reason"]["code"] == "editor.advice_refused_malformed"
    assert b"secret headline" not in jcs_bytes(raw_delivery.record)
    assert b"body words" not in jcs_bytes(raw_delivery.record)


def test_empty_menu_is_explicit_absence_and_baseline() -> None:
    data = bundle()
    empty_world = data.empty_world
    empty_baseline_paper = data.empty_baseline_paper
    assert list(empty_world.option_items) == []
    assert empty_world.choices == ()
    assert empty_world.baseline_plan.lead is None
    assert empty_world.scope["menu"] == []
    assert empty_world.scope_digest == adviser.digest(empty_world.scope)
    record = adviser.absent_record(empty_world.scope, empty_world.scope_digest, "no_menu")
    assert adviser.record_errors(record) == []
    assert record["status"] == "absent"
    assert record["proposal_digest"] is None
    assert record["reason"]["params"]["why"] == "no_menu"
    assert "accepted_order" not in record
    compilation = adviser.compile_record(empty_world, record, empty_baseline_paper)
    assert compilation.outcome == "baseline"
    assert compilation.reason_code == "editor.advice_absent"
    assert compilation.realized_lead is None
    assert_paper_bytes_equal(compilation.paper, empty_baseline_paper)
    direct = adviser.compile_baseline(empty_world)
    assert_paper_bytes_equal(direct, empty_baseline_paper)
    entry = adviser.compile_outcome_entry(
        empty_world.scope, empty_world.scope_digest, record, compilation
    )
    assert adviser.outcome_errors(entry) == []
    assert entry["outcome"] == "baseline"
    assert entry["reason"]["params"]["why"] == "no_menu"


def test_sidecar_shapes_carry_no_content_and_stay_closed() -> None:
    data = bundle()
    world = data.world
    live_records = data.live_records
    sidecars = [
        live_records["absent"],
        live_records["accepted"],
        adviser.late_outcome(
            world.scope,
            world.scope_digest,
            live_records["accepted"],
            adviser.digest(live_records["proposal"]),
        ),
    ]
    forbidden_content_keys = {
        "title",
        "deck",
        "body",
        "prompt",
        "content",
        "text",
        "url",
        "creator",
        "outlet",
        "source_name",
        "history",
        "user_id",
        "account_id",
    }
    for item in sidecars:
        if "record_version" in item:
            assert adviser.record_errors(item) == []
        else:
            assert adviser.outcome_errors(item) == []
        encoded = jcs_bytes(item)
        assert b"Title " not in encoded
        assert b"word word" not in encoded
        assert not set(item) & forbidden_content_keys
        if "record_version" in item:
            assert all(key not in item for key in ("outcome", "fit", "late", "compile_outcome"))
        text = encoded.decode()
        for ignored in ("prompt", "content"):
            assert ignored not in text
    assert SCHEMA_VERSION == "14"
    assert world.scope["contract"] == "adviser-rehearsal-scope/1"
    assert world.scope["decision_kind"] == "lead"
    assert world.scope["policy"]["fallback_uses_order_suffix"] is False
    assert world.scope["policy"]["order_suffix_role"] == (
        "validated_shortlist_evidence_only_never_realized_in_paper"
    )
    assert world.scope["policy"]["order_limit"] == 4
    assert world.scope["policy"]["proposal_effect"] == (
        "accepted_first_option_sets_lead_override_only"
    )
    assert live_records["accepted"]["accepted_order"] == ["opt-03", "opt-01"]
    assert live_records["accepted"]["reason"]["params"]["option"] == "opt-03"
    assert live_records["absent"]["reason"]["params"]["why"] == "no_proposal"
