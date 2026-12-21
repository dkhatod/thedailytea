"""Focused proofs for the desk-flow day x frame oracle and its coverage gates."""

from __future__ import annotations

import pytest

from app.curated.probes import review
from app.curated.probes.day_source import MEASURED
from tests import curated_desk_flow_oracle as oracle

private_only = pytest.mark.skipif(
    not (oracle.CORPUS.is_dir() or oracle.REFETCHED.is_dir()),
    reason=oracle.SKIP_REASON,
)


@private_only
def test_raw_inventory_matches_the_frozen_desk_eligibility() -> None:
    raw, duplicates = oracle.raw_desk_days()
    assert not duplicates, f"a day appears in both sources: {duplicates}"
    assert set(raw) == set(oracle.FROZEN_ELIGIBLE), {
        "missing": sorted(oracle.FROZEN_ELIGIBLE - set(raw)),
        "unexpected": sorted(set(raw) - oracle.FROZEN_ELIGIBLE),
    }
    assert set(oracle.eligible_days()) == set(oracle.FROZEN_ELIGIBLE)
    paired = {oracle.legacy_name_for(name) for name in oracle.FROZEN_ELIGIBLE}
    assert paired == set(oracle.FROZEN_LEGACY_NO_DESKS), {
        "missing_pairs": sorted(oracle.FROZEN_LEGACY_NO_DESKS - paired),
        "extra_pairs": sorted(paired - oracle.FROZEN_LEGACY_NO_DESKS),
    }
    assert len(oracle.FROZEN_ELIGIBLE) == 16
    assert len(oracle.FROZEN_LEGACY_NO_DESKS) == 14


def test_coverage_failures_expose_a_bad_late_dropped_or_duplicate_day() -> None:
    expected = sorted(oracle.FROZEN_ELIGIBLE)
    assert oracle.coverage_failures(expected, expected) == []
    late = expected[-1]
    bad_late = [*expected[:-1], "bogus-late-day"]
    failures = oracle.coverage_failures(bad_late, expected)
    assert any("missing days" in one and late in one for one in failures), failures
    assert any("unexpected days" in one and "bogus-late-day" in one for one in failures), failures
    dropped = expected[:-1]
    failures = oracle.coverage_failures(dropped, expected)
    assert any("missing days" in one and late in one for one in failures), failures
    duplicated = [*expected, late]
    failures = oracle.coverage_failures(duplicated, expected)
    assert any("duplicate days" in one and late in one for one in failures), failures


def test_matrix_failures_require_every_day_and_both_frames() -> None:
    days = sorted(oracle.FROZEN_ELIGIBLE)
    complete = [(day, frame) for day in days for frame in oracle.FRAMES]
    assert oracle.matrix_failures(complete, days) == []
    dropped_one_frame = complete[:-1]
    failures = oracle.matrix_failures(dropped_one_frame, days)
    assert any("missing days" in one and "/phone" in one for one in failures), failures
    duplicated_pair = [*complete, complete[-1]]
    duplicates = oracle.matrix_failures(duplicated_pair, days)
    assert any("duplicate days" in one for one in duplicates), duplicates


@private_only
def test_one_day_loader_equals_the_frozen_legacy_entries() -> None:
    previous = review.MEASURED
    review.real_day_plans.cache_clear()
    review.MEASURED = MEASURED
    try:
        plans = {name: (plan, pool) for name, plan, pool in review.real_day_plans()}
    finally:
        review.MEASURED = previous
        review.real_day_plans.cache_clear()
    eligible = {name for name, (plan, _pool) in plans.items() if plan.desks}
    assert eligible == set(oracle.FROZEN_ELIGIBLE)
    assert set(plans) - eligible == set(oracle.FROZEN_LEGACY_NO_DESKS)
    for name in (
        "nopictures-2026-11-13-desks",
        "quiet-2026-11-10-desks",
        "watching-2026-11-28-desks",
    ):
        plan, pool = plans[name]
        loaded_plan, loaded_facts = oracle.day_reader(name)
        assert loaded_plan.model_dump() == plan.model_dump(), name
        assert {one: facts.model_dump() for one, facts in loaded_facts.items()} == {
            item.item_id: item.model_dump() for item in pool
        }, name
    for legacy in ("nopictures-2026-11-13", "quiet-2026-11-10"):
        plan, pool = plans[legacy]
        loaded_plan, loaded_facts = oracle.legacy_reader(legacy)
        assert loaded_plan.model_dump() == plan.model_dump(), legacy
        assert {one: facts.model_dump() for one, facts in loaded_facts.items()} == {
            item.item_id: item.model_dump() for item in pool
        }, legacy


@private_only
def test_composed_copies_are_isolated_from_the_shared_snapshot() -> None:
    first = oracle.composed_copy(oracle.WITNESS_DAY, "a4")
    second = oracle.composed_copy(oracle.WITNESS_DAY, "a4")
    assert first is not second
    assert first.model_dump() == second.model_dump()
    before = oracle.composed_copy(oracle.WITNESS_DAY, "a4").model_dump()
    first.pages.clear()
    assert oracle.composed_copy(oracle.WITNESS_DAY, "a4").model_dump() == before
