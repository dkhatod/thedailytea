"""Accepted alternative visibility, order-suffix inertness, fallback and replay witnesses."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any, cast

import pytest

from app.curated.contracts.common import SCHEMA_VERSION
from app.curated.flow import axes
from app.curated.flow.printed import printed_order
from app.services.curated_compose import CuratedFailure
from app.services.jcs import jcs_bytes
from tests import adviser_rehearsal as adviser
from tests.adviser_rehearsal_case import (
    SCOPE_DIGEST,
    assert_paper_bytes_equal,
    bundle,
    refusing_compose,
)


def test_accepted_alternative_is_visible_and_keeps_reasons_and_critic() -> None:
    data = bundle()
    world = data.world
    baseline_paper = data.baseline_paper
    advised_paper = data.advised_paper
    live_records = data.live_records
    record = live_records["accepted"]
    assert record["status"] == "accepted"
    assert record["accepted_order"] == ["opt-03", "opt-01"]
    assert record["proposal_digest"] == adviser.digest(live_records["proposal"])
    compilation = adviser.compile_record(
        world, record, baseline_paper, cache={"opt-03": advised_paper}
    )
    assert compilation.outcome == "compiled_as_advised"
    assert compilation.reason_code == "editor.advice_accepted"
    assert compilation.attempts == ("opt-03",)
    assert not compilation.fallback
    assert compilation.realized_lead == "opt-03"
    assert "incumbent" not in {axis.name for axis in world.style.judge_axes}
    assert "incumbent" not in {axis.name for axis in axes.DEFAULTS}
    advised_item = world.option_items["opt-03"]
    baseline_item = world.option_items["opt-01"]
    assert advised_paper.plans.editorial.lead == advised_item
    assert baseline_paper.plans.editorial.lead == baseline_item
    assert advised_paper.plans.editorial.lead != baseline_paper.plans.editorial.lead
    assert_paper_bytes_equal(advised_paper, compilation.paper)
    assert all(
        advised_paper.page_bytes[frame] != baseline_paper.page_bytes[frame]
        for frame in advised_paper.page_bytes
    )
    forbidden_keys = {
        "advice",
        "adviser",
        "advice_record",
        "proposal_digest",
        "scoped_input_digest",
        "accepted_order",
        "record_version",
        "outcome_version",
    }

    def keys(value: Any) -> set[str]:
        if isinstance(value, Mapping):
            found = set(value)
            for nested in value.values():
                found |= keys(nested)
            return found
        if isinstance(value, list):
            found: set[str] = set()
            for nested in value:
                found |= keys(nested)
            return found
        return set()

    for frame_id, plan in advised_paper.plans.page_plans.items():
        stored = advised_paper.stored[frame_id]
        assert stored["schema_version"] == SCHEMA_VERSION == "14"
        assert not keys(stored) & forbidden_keys
        assert SCOPE_DIGEST.encode() not in advised_paper.page_bytes[frame_id]
        assert (
            adviser.digest(live_records["proposal"]).encode()
            not in advised_paper.page_bytes[frame_id]
        )
        lead_findings = [one for one in plan.findings if one.code == "editor.lead_eligible"]
        assert len(lead_findings) == 1
        assert lead_findings[0].params["item"] == advised_item
        assert lead_findings[0].params["weight"] == world.option_features["opt-03"]["weight"]
        assert lead_findings[0].params["minutes"] == world.option_features["opt-03"]["minutes"]
        assert lead_findings[0].params["rule"] == world.option_features["opt-03"]["rule"]
        assert "art_capacity" in lead_findings[0].params
        assert "art_capacity" not in world.option_features["opt-03"]
        printed = printed_order(plan.pages)
        assert printed[0] == advised_item
        assert len(printed) == len(set(printed)) == len(world.choices) == 6
        assert set(printed) == set(world.option_items.values())
        assert [one for one in plan.findings if one.code == "layout.cover_admissible"]
        chosen = next(one for one in plan.findings if one.code == "arrangement.chosen")
        assert chosen.params["variant"] == 0
        tried = str(chosen.params["tried"]).split(",")
        assert all(f"@lead:{advised_item}" in token for token in tried)
        assert not [one for one in plan.findings if one.code == "critic.check_failed"]
        advised_critic = cast(Mapping[str, Any], advised_paper.plans.critic[frame_id])
        assert cast(Mapping[str, Any], advised_critic["by_rule"]).get("once", 0) == 0
    for frame_id in baseline_paper.plans.critic:
        baseline_critic = baseline_paper.plans.critic[frame_id]
        advised_critic = advised_paper.plans.critic[frame_id]
        assert advised_critic["pages"] == baseline_critic["pages"]
        assert advised_critic["badness"] == baseline_critic["badness"]
        assert advised_critic["findings"] == baseline_critic["findings"]
        baseline_summary = cast(Mapping[str, Any], baseline_critic)
        assert advised_critic["by_rule"] == baseline_summary["by_rule"]
        assert cast(Mapping[str, Any], advised_critic["by_rule"]).get("once", 0) == 0
    direct = adviser.compile_baseline(world)
    assert_paper_bytes_equal(direct, baseline_paper)


def test_order_suffix_is_shortlist_evidence_only() -> None:
    data = bundle()
    world = data.world
    baseline_paper = data.baseline_paper
    advised_paper = data.advised_paper
    live_records = data.live_records
    short = copy.deepcopy(live_records["proposal"])
    short["order"] = ["opt-03"]
    short["rationale"] = [entry for entry in short["rationale"] if entry["option_id"] == "opt-03"]
    verdict_one = adviser.validate_proposal(short, world.scope, world.scope_digest)
    verdict_two = adviser.validate_proposal(
        live_records["proposal"], world.scope, world.scope_digest
    )
    assert verdict_one.status == verdict_two.status == "accepted"
    record_one = adviser.seal_record(world.scope, world.scope_digest, verdict_one)
    record_two = adviser.seal_record(world.scope, world.scope_digest, verdict_two)
    assert record_one["accepted_order"] == ["opt-03"]
    assert record_two["accepted_order"] == ["opt-03", "opt-01"]
    assert record_one["proposal_digest"] != record_two["proposal_digest"]
    assert adviser.digest(record_one) != adviser.digest(record_two)
    compile_one = adviser.compile_record(
        world, record_one, baseline_paper, cache={"opt-03": advised_paper}
    )
    compile_two = adviser.compile_record(
        world, record_two, baseline_paper, cache={"opt-03": advised_paper}
    )
    assert compile_one.attempts == compile_two.attempts == ("opt-03",)
    assert compile_one.realized_lead == compile_two.realized_lead == "opt-03"
    assert_paper_bytes_equal(compile_one.paper, compile_two.paper)
    assert_paper_bytes_equal(compile_one.paper, advised_paper)
    entry_one = adviser.compile_outcome_entry(
        world.scope, world.scope_digest, record_one, compile_one
    )
    entry_two = adviser.compile_outcome_entry(
        world.scope, world.scope_digest, record_two, compile_two
    )
    assert adviser.outcome_errors(entry_one) == []
    assert adviser.outcome_errors(entry_two) == []
    assert entry_one["record_digest"] != entry_two["record_digest"]
    assert entry_one["proposal_digest"] != entry_two["proposal_digest"]
    assert entry_one["reason"]["code"] == entry_two["reason"]["code"] == "editor.advice_accepted"
    assert "opt-01" not in record_one["accepted_order"]


def test_fit_refusal_falls_back_once_to_exact_baseline() -> None:
    data = bundle()
    world = data.world
    baseline_paper = data.baseline_paper
    live_records = data.live_records
    record = copy.deepcopy(live_records["accepted"])
    before = adviser.digest(record)
    compilation = adviser.compile_record(world, record, baseline_paper, compose=refusing_compose)
    assert compilation.outcome == "fallback_baseline"
    assert compilation.reason_code == "editor.advice_fallback_baseline"
    assert compilation.params == {
        "decision_kind": "lead",
        "option": "opt-03",
        "baseline_option": "opt-01",
        "cause": "page_unsettable",
    }
    assert compilation.attempts == ("opt-03",)
    assert compilation.fallback
    assert compilation.realized_lead == "opt-01"
    assert_paper_bytes_equal(compilation.paper, baseline_paper)
    assert adviser.digest(record) == before
    entry = adviser.compile_outcome_entry(world.scope, world.scope_digest, record, compilation)
    assert adviser.outcome_errors(entry) == []
    assert entry["outcome"] == "fallback_baseline"
    unfit = adviser.build_world(title_words=240)
    assert len(unfit.choices) == 6
    unfit_baseline = adviser.compile_baseline(unfit)
    unfit_proposal = copy.deepcopy(live_records["proposal"])
    unfit_proposal["scoped_input_digest"] = unfit.scope_digest
    verdict = adviser.validate_proposal(unfit_proposal, unfit.scope, unfit.scope_digest)
    assert verdict.status == "accepted"
    unfit_record = adviser.seal_record(unfit.scope, unfit.scope_digest, verdict)
    unfit_before = adviser.digest(unfit_record)
    with pytest.raises(CuratedFailure) as refused:
        adviser.compile_advised(unfit, "opt-03")
    refused_reason = cast(Mapping[str, Any], refused.value.reason)
    refused_params = cast(Mapping[str, Any], refused_reason["params"])
    assert refused_params["error"] == "exhibit_plate_too_tall"
    natural = adviser.compile_record(unfit, unfit_record, unfit_baseline)
    assert natural.outcome == "fallback_baseline"
    assert natural.params["cause"] == "exhibit_plate_too_tall"
    assert natural.attempts == ("opt-03",)
    assert natural.fallback
    assert_paper_bytes_equal(natural.paper, unfit_baseline)
    assert adviser.digest(unfit_record) == unfit_before
    natural_entry = adviser.compile_outcome_entry(
        unfit.scope, unfit.scope_digest, unfit_record, natural
    )
    assert adviser.outcome_errors(natural_entry) == []


def test_replay_with_adviser_removed_is_byte_identical_and_idempotent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = bundle()
    world = data.world
    baseline_paper = data.baseline_paper
    live_records = data.live_records
    record = copy.deepcopy(live_records["accepted"])
    record_digest = adviser.digest(record)

    def blocked(*_: Any, **__: Any) -> Any:
        raise AssertionError("the proposer was called during replay")

    monkeypatch.setattr(adviser, "read_recorded_proposal", blocked)
    first = adviser.compile_record(world, record, baseline_paper)
    second = adviser.compile_record(world, record, baseline_paper)
    assert first.outcome == second.outcome == "compiled_as_advised"
    assert first.attempts == second.attempts == ("opt-03",)
    assert_paper_bytes_equal(first.paper, second.paper)
    entry_one = adviser.compile_outcome_entry(world.scope, world.scope_digest, record, first)
    entry_two = adviser.compile_outcome_entry(world.scope, world.scope_digest, record, second)
    assert jcs_bytes(entry_one) == jcs_bytes(entry_two)
    assert adviser.outcome_errors(entry_one) == []
    assert adviser.digest(record) == record_digest
    log = adviser.OutcomeLog()
    log.append(entry_one)
    log.append(entry_two)
    assert len(log.entries) == 1
    assert jcs_bytes(log.entries[0]) == jcs_bytes(entry_one)
    absent = live_records["absent"]
    absent_first = adviser.compile_record(world, absent, baseline_paper)
    absent_second = adviser.compile_record(world, absent, baseline_paper)
    assert_paper_bytes_equal(absent_first.paper, baseline_paper)
    assert_paper_bytes_equal(absent_second.paper, baseline_paper)
    absent_entry_one = adviser.compile_outcome_entry(
        world.scope, world.scope_digest, absent, absent_first
    )
    absent_entry_two = adviser.compile_outcome_entry(
        world.scope, world.scope_digest, absent, absent_second
    )
    assert jcs_bytes(absent_entry_one) == jcs_bytes(absent_entry_two)
    assert absent_entry_one["outcome"] == "baseline"
    assert absent_entry_one["proposal_digest"] is None
