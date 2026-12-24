from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.core.job_error_contract import job_error
from app.core.job_retry import (
    DEFAULT_RETRY_POLICY,
    RetryAction,
    RetryPolicy,
    retry_decision,
)

NOW = datetime(2026, 10, 13, 12, 0, tzinfo=UTC)


class FixedUniform:
    def __init__(self, ratio: float) -> None:
        self.ratio = ratio

    def uniform(self, low: float, high: float) -> float:
        return low + (high - low) * self.ratio


def test_default_retry_policy_is_finite_and_positive() -> None:
    assert DEFAULT_RETRY_POLICY.base_delay > timedelta(0)
    assert DEFAULT_RETRY_POLICY.factor >= 2
    assert DEFAULT_RETRY_POLICY.max_delay >= DEFAULT_RETRY_POLICY.base_delay
    assert DEFAULT_RETRY_POLICY.deadline > timedelta(0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"base_delay": timedelta(0)},
        {"factor": 1},
        {"max_delay": timedelta(seconds=1), "base_delay": timedelta(seconds=2)},
        {"deadline": timedelta(0)},
    ],
)
def test_retry_policy_refuses_unbounded_configuration(kwargs: Any) -> None:
    with pytest.raises(ValueError):
        RetryPolicy(**kwargs)


def test_retry_policy_ceiling_and_jitter_are_bounded_and_reproducible() -> None:
    policy = RetryPolicy(
        base_delay=timedelta(seconds=10),
        factor=2,
        max_delay=timedelta(seconds=30),
        deadline=timedelta(hours=1),
    )
    assert policy.ceiling(1) == timedelta(seconds=10)
    assert policy.ceiling(2) == timedelta(seconds=20)
    assert policy.ceiling(3) == timedelta(seconds=30)
    assert policy.ceiling(100) == timedelta(seconds=30)
    with pytest.raises(ValueError):
        policy.ceiling(0)

    low = policy.delay(2, FixedUniform(0.0))
    high = policy.delay(2, FixedUniform(1.0))
    assert low == timedelta(0)
    assert high == timedelta(seconds=20)
    assert timedelta(0) <= high <= policy.max_delay

    first = policy.delay(3, random.Random(42))  # noqa: S311 - seeded jitter, never a secret
    second = policy.delay(3, random.Random(42))  # noqa: S311 - seeded jitter, never a secret
    assert first == second
    assert timedelta(0) <= first <= timedelta(seconds=30)


def test_retry_decision_retries_retryable_errors_within_policy() -> None:
    policy = RetryPolicy(
        base_delay=timedelta(seconds=10),
        factor=2,
        max_delay=timedelta(seconds=20),
        deadline=timedelta(hours=1),
    )
    decision = retry_decision(
        "provider_unavailable",
        attempts=1,
        max_attempts=5,
        created_at=NOW,
        now=NOW + timedelta(minutes=5),
        policy=policy,
        rng=FixedUniform(0.5),
    )
    assert decision.action is RetryAction.RETRY
    assert decision.run_at == NOW + timedelta(minutes=5, seconds=5)


def test_retry_decision_permanent_error_never_retries() -> None:
    for code in ("compose_failed", "edition_page_limit", "cancelled", "unknown_worker_code"):
        decision = retry_decision(
            code,
            attempts=1,
            max_attempts=5,
            created_at=NOW,
            now=NOW,
            rng=FixedUniform(1.0),
        )
        assert decision.action is RetryAction.PERMANENT
        assert decision.run_at is None


def test_retry_decision_marks_exhausted_attempts_dead() -> None:
    decision = retry_decision(
        "stale_running",
        attempts=5,
        max_attempts=5,
        created_at=NOW,
        now=NOW,
        rng=FixedUniform(1.0),
    )
    assert decision.action is RetryAction.EXHAUSTED
    assert decision.run_at is None


def test_retry_decision_deadline_boundary_and_delay_overflow() -> None:
    policy = RetryPolicy(
        base_delay=timedelta(seconds=10),
        factor=2,
        max_delay=timedelta(seconds=20),
        deadline=timedelta(hours=1),
    )
    before = retry_decision(
        "stale_running",
        attempts=1,
        max_attempts=5,
        created_at=NOW,
        now=NOW + timedelta(hours=1) - timedelta(seconds=1),
        policy=policy,
        rng=FixedUniform(0.0),
    )
    assert before.action is RetryAction.RETRY
    at_deadline = retry_decision(
        "stale_running",
        attempts=1,
        max_attempts=5,
        created_at=NOW,
        now=NOW + timedelta(hours=1),
        policy=policy,
        rng=FixedUniform(0.0),
    )
    assert at_deadline.action is RetryAction.DEADLINE
    overflow = retry_decision(
        "stale_running",
        attempts=1,
        max_attempts=5,
        created_at=NOW,
        now=NOW + timedelta(minutes=59, seconds=51),
        policy=policy,
        rng=FixedUniform(1.0),
    )
    assert overflow.action is RetryAction.DEADLINE


def test_job_error_contract_uses_kernel_categories_for_registered_errors() -> None:
    assert job_error("provider_unavailable") == {
        "code": "provider_unavailable",
        "category": "dependency",
        "retryable": True,
    }
    assert job_error("rate_limited") == {
        "code": "rate_limited",
        "category": "rate_limit",
        "retryable": True,
    }
    assert job_error("validation_error") == {
        "code": "validation_error",
        "category": "validation",
        "retryable": False,
    }
    assert job_error("no_such_code") == {
        "code": "compose_failed",
        "category": "internal",
        "retryable": False,
    }
