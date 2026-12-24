"""Shared rehearsal scenario: synthetic world, compiled baseline/advised papers, probe fields."""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from typing import Any

from app.curated.flow.placement_errors import PageUnsettable
from app.services.curated_compose import CuratedFailure, compose_plans
from tests import adviser_rehearsal as adviser

DOCS = adviser.fixture_documents()
SCOPE_DOCUMENT = DOCS["scope"]["scope_document"]
SCOPE_DIGEST = adviser.digest(SCOPE_DOCUMENT)
BASE_PROPOSAL = DOCS["alternative"]["proposal"]
PROBES = DOCS["probes"]["probes"]
FIXTURE_RECORD_A = DOCS["baseline"]["recorded_advice"]
FIXTURE_RECORD_B = DOCS["alternative"]["recorded_advice"]
PROSE_EXPECTED = {"note", "order_suffix_check", "fallback_note"}
HOST_DEFAULT = {"slot": "open", "menu": "six_options", "fit": "accepts_opt_03"}


@dataclass(frozen=True)
class Bundle:
    world: adviser.World
    empty_world: adviser.World
    baseline_paper: adviser.Paper
    advised_paper: adviser.Paper
    empty_baseline_paper: adviser.Paper
    live_records: dict[str, Any]


@cache
def bundle() -> Bundle:
    world = adviser.build_world()
    empty_world = adviser.build_empty_world()
    baseline_paper = adviser.compile_baseline(world)
    advised_paper = adviser.compile_advised(world, "opt-03")
    empty_baseline_paper = adviser.compile_baseline(empty_world)
    proposal = copy.deepcopy(BASE_PROPOSAL)
    proposal["scoped_input_digest"] = world.scope_digest
    verdict = adviser.validate_proposal(proposal, world.scope, world.scope_digest)
    assert verdict.status == "accepted"
    live_records = {
        "proposal": proposal,
        "absent": adviser.absent_record(world.scope, world.scope_digest, "no_proposal"),
        "accepted": adviser.seal_record(world.scope, world.scope_digest, verdict),
    }
    return Bundle(
        world=world,
        empty_world=empty_world,
        baseline_paper=baseline_paper,
        advised_paper=advised_paper,
        empty_baseline_paper=empty_baseline_paper,
        live_records=live_records,
    )


def refusing_compose(**_: Any) -> Any:
    raise CuratedFailure("compose", PageUnsettable("host fit refused opt-03"))


def evaluate_probe(
    probe: Mapping[str, Any],
    *,
    world: adviser.World,
    empty_world: adviser.World,
    scope: Mapping[str, Any],
    scope_digest: str,
    base_proposal: Mapping[str, Any],
    absent_record: Mapping[str, Any],
    accepted_record: Mapping[str, Any],
    baseline_paper: adviser.Paper,
    empty_baseline_paper: adviser.Paper,
    advised_paper: adviser.Paper,
) -> dict[str, Any]:
    host = {**HOST_DEFAULT, **probe.get("host_state", {})}
    if host["menu"] == "empty":
        record = adviser.absent_record(scope, scope_digest, "no_menu")
        compilation = adviser.compile_record(empty_world, record, empty_baseline_paper)
        entry = adviser.compile_outcome_entry(scope, scope_digest, record, compilation)
        return {
            "record": record,
            "compilation": compilation,
            "compile_entry": entry,
            "late_entry": None,
            "sealed_before": None,
            "sealed_after": None,
            "baseline_paper": empty_baseline_paper,
            "advised_paper": advised_paper,
        }
    proposal = copy.deepcopy(base_proposal)
    if "patch" in probe:
        proposal = adviser.merge_patch(proposal, probe["patch"])
    sealed = None
    if host["slot"] == "sealed_absent":
        sealed = absent_record
    elif host["slot"] == "sealed_base_accepted":
        sealed = accepted_record
    delivery = adviser.deliver(proposal, scope, scope_digest, sealed_record=sealed)
    record = delivery.record
    compose = refusing_compose if host["fit"] == "refuses_opt_03" else compose_plans
    compilation = adviser.compile_record(
        world,
        record,
        baseline_paper,
        compose=compose,
        cache={"opt-03": advised_paper},
    )
    entry = adviser.compile_outcome_entry(scope, scope_digest, record, compilation)
    return {
        "record": record,
        "compilation": compilation,
        "compile_entry": entry,
        "late_entry": delivery.late_entry,
        "sealed_before": delivery.sealed_before,
        "sealed_after": delivery.sealed_after,
        "baseline_paper": baseline_paper,
        "advised_paper": advised_paper,
    }


def result_fields(bundle: Mapping[str, Any]) -> dict[str, Any]:
    record = bundle["record"]
    compilation = bundle["compilation"]
    result: dict[str, Any] = {
        "record_status": record["status"],
        "record_reason_code": record["reason"]["code"],
        "outcome": compilation.outcome,
        "outcome_reason_code": compilation.reason_code,
        "baseline": adviser.papers_equal(compilation.paper, bundle["baseline_paper"]),
        "realized_lead": compilation.realized_lead,
    }
    late_entry = bundle["late_entry"]
    if late_entry is not None:
        before = bundle["sealed_before"]
        after = bundle["sealed_after"]
        result["late_event"] = late_entry["outcome"]
        result["late_event_reason_code"] = late_entry["reason"]["code"]
        result["sealed_record_unchanged"] = adviser.digest(before) == adviser.digest(after)
        result["late_proposal_digest_differs_from_sealed"] = (
            late_entry["proposal_digest"] != before["proposal_digest"]
        )
    if "accepted_order" in record:
        result["sealed_order"] = record["accepted_order"]
    why = record["reason"]["params"].get("why")
    if why is not None:
        result["why"] = why
    return result


def assert_paper_bytes_equal(left: adviser.Paper, right: adviser.Paper) -> None:
    assert left.page_bytes.keys() == right.page_bytes.keys()
    for frame in left.page_bytes:
        assert left.page_bytes[frame] == right.page_bytes[frame], frame
        assert left.wire[frame].keys() == right.wire[frame].keys()
        for slice_n in left.wire[frame]:
            assert left.wire[frame][slice_n].gzip == right.wire[frame][slice_n].gzip
            assert left.wire[frame][slice_n].etag == right.wire[frame][slice_n].etag
